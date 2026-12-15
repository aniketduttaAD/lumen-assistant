"""The only entry to a hosted model: meter, call, retry, fall back, and report how it finished.

One deadline covers retries and the fallback. At most ``MAX_RETRIES`` retries per model and one
fallback model; nothing is retried once output has reached the user.
"""

import time
from collections.abc import Callable, Iterator

import frappe
from frappe import _

from lumen_assistant.chat.engine import constants, router
from lumen_assistant.chat.engine.providers.base import BaseLLMProvider, ProviderError, SafetyBlocked
from lumen_assistant.chat.engine.tokens import estimate, meter, policy

STOP, LENGTH, TOOL, SAFETY = "stop", "length", "tool", "safety"


class Call:
    """One logical model call. ``events()`` yields what to show; the outcome is left on the object."""

    def __init__(
        self,
        provider: BaseLLMProvider,
        *,
        purpose: str,
        user: str,
        tier: str,
        model: str,
        system: str,
        contents: list[dict],
        declarations: list[dict],
        thinking: str | None,
        web_search: bool = False,
        session_id: str | None = None,
        message_id: str | None = None,
        context: dict | None = None,
        route_reason: str | None = None,
        deadline: float | None = None,
        cancelled: Callable[[], bool] = lambda: False,
        tools_loaded_count: int | None = None,
        compacted: bool = False,
    ):
        self.provider = provider
        self.purpose = purpose
        self.user = user
        self.tier = tier
        self.model = model
        self.system = system
        self.contents = contents
        self.declarations = declarations
        self.thinking = thinking
        self.web_search = web_search
        self.session_id = session_id
        self.message_id = message_id
        self.context = context
        self.route_reason = route_reason
        self.deadline = deadline or time.monotonic() + constants.TURN_TIMEOUT_SECONDS
        self.cancelled = cancelled
        self.tools_loaded_count = tools_loaded_count
        self.compacted = compacted
        # Outcome
        self.calls: list[dict] = []
        self.content: dict | None = None
        self.finish: str = STOP
        self.text = ""
        self.cost = 0.0
        self.tokens = 0
        self.invalid_arguments = 0

    def events(self) -> Iterator[dict]:
        """``text``, ``thinking``, ``grounding`` and ``fallback`` chunks. Raises ProviderError,
        SafetyBlocked or meter.LimitReached."""
        cap = policy.output_cap(self.tier, self.model)
        fallback_used = False
        retries = 0
        empty_retried = length_retried = False
        while True:
            if self.cancelled():
                return
            if time.monotonic() >= self.deadline:
                raise ProviderError(_("The model took too long to answer."))
            produced: list[bool] = []
            try:
                yield from self._attempt(cap, produced, retries, fallback_used)
            except SafetyBlocked:
                raise
            except ProviderError as error:
                if getattr(error, "invalid_arguments", False):
                    self.invalid_arguments += 1
                if produced:
                    raise
                wait = min(error.retry_after or 2**retries, policy.RETRY_AFTER_CAP_SECONDS)
                if error.retryable and retries < policy.MAX_RETRIES and self._time_left() > wait:
                    retries += 1
                    time.sleep(wait)
                    continue
                fallback = self._fallback() if error.retryable and not fallback_used else None
                if not fallback:
                    raise
                yield {"type": "fallback", "from": self.model, "to": fallback, "reason": str(error)[:200]}
                self.model, fallback_used, retries = fallback, True, 0
                cap = policy.output_cap(self.tier, self.model)
                continue
            if self.cancelled():
                return
            if self.finish == LENGTH and self.calls:
                # Never run a partial tool call: once more with room to finish it.
                self.calls, self.content = [], None
                if length_retried or produced:
                    return
                length_retried, cap = True, cap * 2
                continue
            if not self.text and not self.calls and self.finish == STOP and not empty_retried:
                empty_retried = True
                continue
            return

    def _attempt(self, cap: int, produced: list, retries: int, fallback_used: bool) -> Iterator[dict]:
        tier = policy.TIERS[self.tier]
        estimated = estimate.calibrated(
            self.model, estimate.request(self.system, self.contents, self.declarations)
        )
        output = min(cap, policy.PURPOSE_OUTPUT_CAPS.get(self.purpose, tier.typical_output))
        reservation = meter.reserve(
            self.user,
            estimated + output,
            meter.cost_of(self.model, {"prompt": estimated, "completion": output}),
        )
        self.calls, self.content, self.finish = [], None, STOP
        usage, text, error = {}, "", None
        started, first_at = time.monotonic(), None
        try:
            for chunk in self.provider.stream(
                model=self.model,
                system=self.system,
                contents=self.contents,
                tools=self.declarations,
                thinking_level=self.thinking,
                web_search=self.web_search,
                max_output=cap,
                timeout=max(1.0, min(constants.PROVIDER_TIMEOUT_SECONDS, self._time_left())),
            ):
                kind = chunk["type"]
                if first_at is None and kind in ("text", "thinking", "tool_call"):
                    first_at = time.monotonic()
                if kind in ("text", "thinking", "grounding"):
                    if kind == "text":
                        text += chunk["text"]
                        self.text += chunk["text"]
                    produced.append(True)
                    yield chunk
                elif kind == "tool_call":
                    self.calls.append({"id": chunk["id"], "name": chunk["name"], "args": chunk["args"]})
                elif kind == "usage":
                    usage = chunk
                elif kind == "finish":
                    self.content = chunk["content"]
                    self.finish = normalise_finish(chunk.get("reason"), bool(self.calls))
                if self.cancelled():
                    break
        except ProviderError as exc:
            error = exc
            raise
        except GeneratorExit:
            raise
        except Exception as exc:
            error = ProviderError(str(exc), retryable=True)
            raise error from exc
        finally:
            self._account(
                reservation,
                usage,
                estimated,
                text,
                error,
                started,
                first_at,
                retries=retries,
                fallback_used=fallback_used,
            )

    def _account(
        self, reservation, usage, estimated, text, error, started, first_at, *, retries, fallback_used
    ) -> None:
        """Settle and log. No usage and no output means nothing was generated: it costs nothing."""
        is_estimate = False
        if usage:
            estimate.observe(
                self.model,
                estimate.request(self.system, self.contents, self.declarations),
                usage.get("prompt", 0),
            )
        elif text or (error is None and self.content is None):
            # Cut before the provider reported usage (Stop, worker exit): estimate and mark it.
            completion = estimate.text(text)
            usage = {"prompt": estimated, "completion": completion, "total": estimated + completion}
            is_estimate = True
        try:
            row = meter.record(
                user=self.user,
                session_id=self.session_id,
                message_id=self.message_id,
                model=usage.get("model") or self.model,
                purpose=self.purpose,
                usage=usage,
                reservation=reservation,
                is_estimate=is_estimate,
                success=error is None,
                error_message=str(error) if error else None,
                context=self.context,
                tier=self.tier,
                route_reason=self.route_reason,
                provider=self.provider.name,
                served_model=usage.get("model"),
                finish_reason=None if error else self.finish,
                estimated_input=estimated,
                prefix_tokens=estimated,
                retries=retries,
                fallback=1 if fallback_used else 0,
                latency_ms=int((time.monotonic() - started) * 1000),
                ttft_ms=int((first_at - started) * 1000) if first_at else None,
                tools_loaded_count=self.tools_loaded_count,
                compacted=1 if self.compacted else 0,
            )
        except Exception:
            frappe.log_error(title="Lumen token log failed", message=f"session_id={self.session_id}")
            return
        self.cost += row["cost"]
        self.tokens += usage.get("total", 0)
        if not self.provider.own_routing:
            if error is None:
                router.record_success(self.model)
            elif getattr(error, "retryable", False):
                router.record_failure(self.model)

    def _fallback(self) -> str | None:
        """OpenRouter falls back inside one request (the ``models`` list), so only Gemini does here."""
        if self.provider.own_routing:
            return None
        return router.fallback_of(self.model)

    def _time_left(self) -> float:
        return self.deadline - time.monotonic()


def normalise_finish(reason: str | None, has_calls: bool) -> str:
    value = (reason or "").lower()
    if value in ("max_tokens", "length"):
        return LENGTH
    if value in ("content_filter", "safety"):
        return SAFETY
    return TOOL if has_calls else STOP


def short(
    purpose: str,
    *,
    user: str,
    prompt: str,
    session_id: str | None = None,
    message_id: str | None = None,
    provider=None,
) -> str:
    """One small non-streamed utility call (compaction, summary, suggestion), metered like any other."""
    from lumen_assistant.chat.engine.providers import get_provider

    provider = provider or get_provider()
    model = policy.tier_model(policy.UTILITY, provider.name)
    cap = policy.PURPOSE_OUTPUT_CAPS[purpose]
    estimated = estimate.text(prompt)
    reservation = meter.reserve(
        user, estimated + cap, meter.cost_of(model, {"prompt": estimated, "completion": cap})
    )
    started = time.monotonic()
    usage, error = {}, None
    try:
        text, usage = provider.generate(model=model, system="", prompt=prompt, max_output=cap)
        return text
    except ProviderError as exc:
        error = exc
        raise
    finally:
        try:
            meter.record(
                user=user,
                session_id=session_id,
                message_id=message_id,
                model=usage.get("model") or model,
                purpose=purpose,
                usage=usage,
                reservation=reservation,
                success=error is None,
                error_message=str(error) if error else None,
                tier=policy.UTILITY,
                provider=provider.name,
                served_model=usage.get("model"),
                estimated_input=estimated,
                latency_ms=int((time.monotonic() - started) * 1000),
            )
        except Exception:
            frappe.log_error(title="Lumen token log failed", message=f"purpose={purpose}")
