// lumen_admin_tools.js
// Tool registry, plugin management, server status, stats, and bulk actions
// for Lumen Admin page.
// Extracted from lumen_admin.js lines 1096-1957

(function() {
    const ns = frappe.lumen_admin;

    // Load server status
    ns.loadServerStatus = function() {
        frappe.call({
            method: "frappe.client.get",
            args: {
                doctype: "Lumen Settings",
                name: "Lumen Settings"  // Required for Single DocTypes
            },
            callback: function(response) {
                if (response.message) {
                    const settings = response.message;
                    const isEnabled = settings.server_enabled;

                    // Update status
                    const statusIcon = $('#server-status-icon');
                    const statusText = $('#server-status-text');
                    const toggleBtn = $('#toggle-server');
                    const toggleText = $('#toggle-server-text');

                    const statusPill = $('#server-status-pill');
                    statusText.text('Lumen');
                    if (isEnabled) {
                        statusIcon.removeClass('inactive').addClass('active');
                        statusPill
                            .removeClass('lumen-status-pill--stopped')
                            .addClass('lumen-status-pill--running')
                            .html('<span class="lumen-status-dot" aria-hidden="true"></span> Running');
                        toggleBtn.removeClass('btn-primary').addClass('btn-danger');
                        toggleText.html(`${ns.icon('square')} Disable`);
                    } else {
                        statusIcon.removeClass('active').addClass('inactive');
                        statusPill
                            .removeClass('lumen-status-pill--running')
                            .addClass('lumen-status-pill--stopped')
                            .html('<span class="lumen-status-dot" aria-hidden="true"></span> Stopped');
                        toggleBtn.removeClass('btn-danger').addClass('btn-primary');
                        toggleText.html(`${ns.icon('play')} Enable`);
                    }

                    // Update MCP Endpoint URL from settings (with fallback)
                    let endpointUrl = settings.mcp_endpoint_url;
                    if (!endpointUrl || endpointUrl === '') {
                        // Generate URL client-side if not set
                        endpointUrl = window.location.origin + '/api/method/lumen_assistant.api.lumen_endpoint.handle_mcp';
                    }
                    $('#lumen-mcp-endpoint').text(endpointUrl);
                }
            },
            error: function(r) {
                frappe.show_alert({
                    message: __('Failed to load server status'),
                    indicator: 'red'
                });
                $('#lumen-mcp-endpoint').text('Error loading endpoint');
            }
        });
    };

    // Toggle server
    ns.toggleServer = function() {
        frappe.call({
            method: "lumen_assistant.api.admin_api.get_server_settings",
            callback: function(response) {
                if (!response.message) return;
                const currentState = response.message.server_enabled;
                const newState = currentState ? 0 : 1;

                const doToggle = function() {
                    frappe.call({
                        method: "lumen_assistant.api.admin_api.update_server_settings",
                        args: { server_enabled: newState },
                        callback: function(result) {
                            if (result.message) {
                                frappe.show_alert({
                                    message: newState ? 'Lumen Server Enabled' : 'Lumen Server Disabled',
                                    indicator: newState ? 'green' : 'orange'
                                });
                                setTimeout(function() { ns.loadServerStatus(); }, 300);
                            }
                        }
                    });
                };

                if (newState === 0) {
                    frappe.confirm(
                        'Disable the Lumen server? All MCP clients will lose access until it is re-enabled.',
                        doToggle
                    );
                } else {
                    doToggle();
                }
            }
        });
    };

    // ── Lumen Chat enablement ────────────────────────────────────────────
    // Reads current state from chat.api.get_chat_status and renders the
    // pill + button. Enabling hot-mounts the widget through the launcher's
    // window.lumenWidgetRemount (disabling calls window.lumenWidgetTeardown), so no
    // page reload is needed once the launcher has been loaded.

    ns.loadChatStatus = function() {
        frappe.call({
            method: "lumen_assistant.chat.api.get_chat_status",
            type: "GET",
            callback: function(response) {
                if (!response.message) return;
                ns._renderChatStatus(response.message.enabled);
            },
            error: function() {
                // Likely a permission denial — hide the card silently.
                $('#lumen-chat-card').hide();
            }
        });
    };

    ns._renderChatStatus = function(isEnabled) {
        const pill = $('#lumen-chat-status-pill');
        const btn = $('#toggle-lumen-chat');
        const btnText = $('#toggle-lumen-chat-text');

        if (isEnabled) {
            pill
                .removeClass('lumen-status-pill--stopped')
                .addClass('lumen-status-pill--running')
                .html('<span class="lumen-status-dot" aria-hidden="true"></span> Enabled');
            btn.removeClass('btn-primary').addClass('btn-danger');
            btnText.html(`${ns.icon('power')} Disable Chat`);
        } else {
            pill
                .removeClass('lumen-status-pill--running')
                .addClass('lumen-status-pill--stopped')
                .html('<span class="lumen-status-dot" aria-hidden="true"></span> Disabled');
            btn.removeClass('btn-danger').addClass('btn-primary');
            btnText.html(`${ns.icon('play')} Enable Chat`);
        }
    };

    ns.toggleLumenChat = function() {
        // Read current state from the pill — avoids an extra round-trip.
        const isEnabled = $('#lumen-chat-status-pill').hasClass('lumen-status-pill--running');
        const newState = isEnabled ? 0 : 1;

        const doToggle = function() {
            $('#toggle-lumen-chat').prop('disabled', true);
            frappe.call({
                method: "lumen_assistant.chat.api.toggle_chat",
                type: "POST",
                args: { enabled: newState },
                callback: function(result) {
                    $('#toggle-lumen-chat').prop('disabled', false);
                    if (!result.message) return;
                    const data = result.message;
                    ns._renderChatStatus(data.enabled);

                    if (data.enabled) {
                        // Hot-mount the widget on this page. The boot hook always sets
                        // the widget entry and the launcher registers
                        // lumenWidgetRemount before its access check, so this works even
                        // if chat was off at page load: remount re-runs the access
                        // check and mounts the widget. Other open Desk tabs pick it up
                        // on their next navigation since can_use_lumen now returns
                        // show_widget: true.
                        if (typeof window.lumenWidgetRemount === 'function') {
                            window.lumenWidgetRemount();
                        }
                        frappe.show_alert({
                            message: 'Lumen Chat enabled.',
                            indicator: 'green'
                        });
                    } else {
                        // Hot-unmount the widget on this page (the launcher's teardown on disable).
                        if (typeof window.lumenWidgetTeardown === 'function') {
                            window.lumenWidgetTeardown();
                        }
                        frappe.show_alert({
                            message: 'Lumen Chat disabled.',
                            indicator: 'orange'
                        });
                    }
                    // The Lumen Tools plugin is auto-synced with the chat
                    // toggle on the server. Refresh the tool registry so the
                    // plugin row reflects the new state without a page reload.
                    if (typeof ns.loadToolRegistry === 'function') {
                        ns.loadToolRegistry();
                    }
                },
                error: function() {
                    $('#toggle-lumen-chat').prop('disabled', false);
                }
            });
        };

        if (newState === 0) {
            frappe.confirm(
                'Disable Lumen Chat? The in-Frappe chat widget and /copilot SPA will become unavailable to users.',
                doToggle
            );
        } else {
            doToggle();
        }
    };

    // Populate the tab-count pills (Tools / Prompts / Skills) at the top of
    // the registry card. Replaces the old standalone stat-card grid.
    ns.loadStats = function() {
        frappe.call({
            method: "lumen_assistant.api.admin_api.get_tool_stats",
            callback: function(response) {
                if (response.message) {
                    const stats = response.message;
                    $('#tab-count-tools').text(stats.total_tools || 0);
                }
            }
        });

        frappe.call({
            method: "lumen_assistant.api.admin_api.get_prompt_templates_list",
            callback: function(response) {
                if (response.message && response.message.success) {
                    $('#tab-count-prompts').text(response.message.total || 0);
                }
            }
        });

        frappe.call({
            method: "lumen_assistant.api.admin_api.get_skills_list",
            callback: function(response) {
                if (response.message && response.message.success) {
                    $('#tab-count-skills').text(response.message.total || 0);
                }
            }
        });
    };

    // Store tools data for filtering
    ns.toolsData = [];

    // Load tool registry based on current view mode
    ns.loadToolRegistry = function() {
        if (ns.state.viewMode === 'plugins') {
            ns.loadPluginView();
        } else {
            ns.loadToolsView();
        }
    };

    // Load plugin view (grouped by plugin)
    ns.loadPluginView = function() {
        // Skip if any toggle is in progress
        if (Object.keys(ns.state.toggleInProgress).length > 0) {
            return;
        }

        frappe.call({
            method: "lumen_assistant.api.admin_api.get_plugin_stats",
            callback: function(response) {
                if (response.message && response.message.plugins) {
                    const plugins = response.message.plugins;
                    if (plugins.length > 0) {
                        const pluginsHtml = plugins.map(plugin => {
                            const isToggling = ns.state.toggleInProgress[`plugin_${plugin.plugin_id}`];
                            return `
                            <div class="lumen-plugin-item ${isToggling ? 'toggle-in-progress' : ''}">
                                <div class="lumen-plugin-header">
                                    <div class="lumen-plugin-info">
                                        <div class="lumen-plugin-name">
                                            ${ns.icon('box')}
                                            ${plugin.name}
                                        </div>
                                    </div>
                                    <div>
                                        <label class="switch" style="margin: 0;">
                                            <input type="checkbox" class="lumen-plugin-toggle"
                                                   data-plugin="${plugin.plugin_id}"
                                                   aria-label="Enable plugin ${frappe.utils.escape_html(plugin.name)}"
                                                   ${plugin.enabled ? 'checked' : ''}
                                                   ${isToggling ? 'disabled' : ''}>
                                            <span class="slider round"></span>
                                        </label>
                                    </div>
                                </div>
                            </div>
                        `}).join('');
                        $('#tool-registry').html(pluginsHtml);

                        // Add toggle handlers
                        $('.lumen-plugin-toggle').off('change').on('change', function() {
                            const pluginName = $(this).data('plugin');
                            const isEnabled = $(this).is(':checked');
                            ns.togglePlugin(pluginName, isEnabled);
                        });
                    } else {
                        $('#tool-registry').html(`
                            <div class="lumen-empty-state">
                                ${ns.icon('box')}
                                <div class="lumen-empty-title">No plugins installed</div>
                                <div class="lumen-empty-subtitle">Install plugins to start registering tools with the MCP server.</div>
                            </div>
                        `);
                    }
                }
            },
            error: function() {
                $('#tool-registry').html('<div style="padding: 20px; text-align: center; color: var(--red-500);">Failed to load plugins</div>');
            }
        });
    };

    // Load individual tools view
    ns.loadToolsView = function() {
        // Skip if any toggle is in progress
        if (Object.keys(ns.state.toggleInProgress).length > 0) {
            return;
        }

        frappe.call({
            method: "lumen_assistant.api.admin_api.get_tool_configurations",
            callback: function(response) {
                if (response.message && response.message.success) {
                    ns.toolsData = response.message.tools;

                    // Populate plugin filter
                    const plugins = [...new Set(ns.toolsData.map(t => t.plugin_name))];
                    const pluginFilter = $('#plugin-filter');
                    pluginFilter.find('option:gt(0)').remove();
                    plugins.forEach(p => {
                        const label = p.replace('_', ' ').replace(/\b\w/g, l => l.toUpperCase());
                        pluginFilter.append(`<option value="${p}">${label}</option>`);
                    });

                    ns.renderToolsList();
                    ns.updateBulkScopeCount();
                } else {
                    $('#tool-registry').html('<div style="padding: 20px; text-align: center; color: var(--red-500);">Failed to load tools</div>');
                }
            },
            error: function() {
                $('#tool-registry').html('<div style="padding: 20px; text-align: center; color: var(--red-500);">Failed to load tools</div>');
            }
        });
    };

    // Reset tool search / filters to defaults and re-render
    ns.clearToolFilters = function() {
        $('#tool-search').val('');
        $('#category-filter').val('');
        $('#plugin-filter').val('');
        ns.renderToolsList();
    };

    // Render filtered tools list
    ns.renderToolsList = function() {
        const searchTerm = $('#tool-search').val().toLowerCase();
        const categoryFilter = $('#category-filter').val();
        const pluginFilter = $('#plugin-filter').val();

        let filteredTools = ns.toolsData.filter(tool => {
            // Search filter
            if (searchTerm && !tool.name.toLowerCase().includes(searchTerm) &&
                !tool.description.toLowerCase().includes(searchTerm)) {
                return false;
            }
            // Category filter - treat 'privileged' and 'dangerous' as equivalent
            if (categoryFilter) {
                const toolCategory = tool.category === 'dangerous' ? 'privileged' : tool.category;
                const filterCategory = categoryFilter === 'dangerous' ? 'privileged' : categoryFilter;
                if (toolCategory !== filterCategory) {
                    return false;
                }
            }
            // Plugin filter
            if (pluginFilter && tool.plugin_name !== pluginFilter) {
                return false;
            }
            return true;
        });

        if (filteredTools.length === 0) {
            const zeroData = !ns.toolsData || ns.toolsData.length === 0;
            if (zeroData) {
                $('#tool-registry').html(`
                    <div class="lumen-empty-state">
                        ${ns.icon('wrench')}
                        <div class="lumen-empty-title">No tools registered</div>
                        <div class="lumen-empty-subtitle">Enable a plugin in the Plugins tab to register tools.</div>
                    </div>
                `);
            } else {
                $('#tool-registry').html(`
                    <div class="lumen-empty-state">
                        ${ns.icon('search')}
                        <div class="lumen-empty-title">No tools match the current filters</div>
                        <button type="button" class="btn btn-xs btn-default lumen-clear-filters-btn">Clear filters</button>
                    </div>
                `);
                $('.lumen-clear-filters-btn').on('click', ns.clearToolFilters);
            }
            return;
        }

        const toolsHtml = filteredTools.map(tool => {
            const isToggling = ns.state.toggleInProgress[`tool_${tool.name}`];
            const pluginDisabled = !tool.plugin_enabled;
            const isPanelOpen = ns.state.openConfigPanels[tool.name];
            const userTagsHtml = (tool.user_access || []).map(u => ns.userTagHtml(tool.name, u.user)).join('');
            const roleTagsHtml = (tool.role_access || []).map(r =>
                `<span class="lumen-role-tag" data-role="${r.role}">
                    ${r.role}
                    <button type="button" class="lumen-role-remove-btn" aria-label="Remove role ${frappe.utils.escape_html(r.role)}" data-tool="${tool.name}" data-role="${r.role}">
                        ${ns.icon('x', { className: 'remove-role', attrs: `data-tool="${tool.name}" data-role="${r.role}"` })}
                    </button>
                </span>`
            ).join('');

            const q = searchTerm;
            const titleHtml = ns.highlight(tool.display_name, q);
            const descHtml = ns.highlight(tool.description || 'No description available', q);
            return `
                <div class="lumen-tool-item-detailed ${isToggling ? 'toggle-in-progress' : ''} ${pluginDisabled ? 'lumen-disabled-overlay' : ''}" data-tool-name="${tool.name}">
                    <div class="lumen-tool-header">
                        <div class="lumen-tool-title">
                            ${titleHtml}
                            <span class="lumen-category-badge ${tool.category}">${tool.category_label}</span>
                        </div>
                        <div class="lumen-tool-actions">
                            <button class="lumen-tool-settings-btn ${isPanelOpen ? 'active' : ''}"
                                    data-tool="${tool.name}"
                                    aria-label="Configure role access for ${frappe.utils.escape_html(tool.display_name)}"
                                    aria-expanded="${isPanelOpen ? 'true' : 'false'}"
                                    title="Configure role access">
                                ${ns.icon('settings')}
                            </button>
                            <label class="switch" style="margin: 0;">
                                <input type="checkbox" class="lumen-tool-toggle"
                                       data-tool="${tool.name}"
                                       aria-label="Enable tool ${frappe.utils.escape_html(tool.display_name)}"
                                       ${tool.tool_enabled ? 'checked' : ''}
                                       ${isToggling || pluginDisabled ? 'disabled' : ''}>
                                <span class="slider round"></span>
                            </label>
                        </div>
                    </div>
                    <div class="lumen-tool-description-wrap">
                        <div class="lumen-tool-description">${descHtml}</div>
                        <button type="button" class="lumen-desc-toggle" aria-expanded="false">Show more</button>
                    </div>
                    <div class="lumen-tool-footer">
                        <span class="lumen-tool-badge">${tool.plugin_display_name}</span>
                        ${pluginDisabled ? `<span class="lumen-plugin-disabled-notice">${ns.icon('circle-alert')} Plugin disabled</span>` : ''}
                        ${tool.role_access_mode !== 'Allow All' ? `<span class="lumen-tool-badge" style="background: var(--blue-100); color: var(--blue-600);">${ns.icon('lock')} Role restricted</span>` : ''}
                    </div>

                    <!-- Configuration Panel -->
                    <div class="lumen-tool-config-panel ${isPanelOpen ? 'open' : ''}" id="config-panel-${tool.name}">
                        <div class="lumen-config-row">
                            <div class="lumen-config-group">
                                <label class="lumen-config-label">Role Access Mode</label>
                                <select class="lumen-config-select lumen-role-mode-select" data-tool="${tool.name}">
                                    <option value="Allow All" ${tool.role_access_mode === 'Allow All' ? 'selected' : ''}>Allow All Users</option>
                                    <option value="Restrict to Listed Roles" ${tool.role_access_mode === 'Restrict to Listed Roles' ? 'selected' : ''}>${__('Restrict to Listed Roles and Users')}</option>
                                </select>
                            </div>
                            <div class="lumen-config-group">
                                <label class="lumen-config-label">Category</label>
                                <select class="lumen-config-select lumen-category-select" data-tool="${tool.name}">
                                    <option value="read_only" ${tool.category === 'read_only' ? 'selected' : ''}>Read Only</option>
                                    <option value="write" ${tool.category === 'write' ? 'selected' : ''}>Write</option>
                                    <option value="read_write" ${tool.category === 'read_write' ? 'selected' : ''}>Read & Write</option>
                                    <option value="privileged" ${tool.category === 'privileged' || tool.category === 'dangerous' ? 'selected' : ''}>Privileged</option>
                                </select>
                            </div>
                        </div>
                        <div class="lumen-config-row lumen-roles-section" data-tool="${tool.name}" style="${tool.role_access_mode !== 'Restrict to Listed Roles' ? 'display: none;' : ''}">
                            <div class="lumen-config-group">
                                <label class="lumen-config-label">Allowed Roles</label>
                                <div class="lumen-role-tags" id="role-tags-${tool.name}">
                                    ${roleTagsHtml}
                                    <button type="button" class="lumen-add-role-btn" data-tool="${tool.name}" aria-label="Add role to ${frappe.utils.escape_html(tool.display_name)}">
                                        ${ns.icon('plus')} Add Role
                                    </button>
                                </div>
                            </div>
                            <div class="lumen-config-group">
                                <label class="lumen-config-label">${__('Allowed Users')}</label>
                                <div class="lumen-role-tags" id="user-tags-${tool.name}">
                                    ${userTagsHtml}
                                    <button type="button" class="lumen-add-role-btn lumen-add-user-btn" data-tool="${tool.name}" aria-label="${__('Add user to {0}', [frappe.utils.escape_html(tool.display_name)])}">
                                        ${ns.icon('plus')} ${__('Add User')}
                                    </button>
                                </div>
                            </div>
                        </div>
                        <div class="lumen-config-actions">
                            <button class="btn btn-xs btn-default lumen-config-cancel" data-tool="${tool.name}">Cancel</button>
                            <button class="btn btn-xs btn-primary lumen-config-save" data-tool="${tool.name}">Save Changes</button>
                        </div>
                    </div>
                </div>
            `;
        }).join('');

        $('#tool-registry').html(toolsHtml);

        // Hide "Show more" toggle on descriptions that don't actually overflow.
        $('#tool-registry .lumen-tool-description-wrap').each(function() {
            const desc = $(this).find('.lumen-tool-description')[0];
            const toggle = $(this).find('.lumen-desc-toggle');
            if (desc && desc.scrollHeight <= desc.clientHeight + 2) {
                toggle.hide();
            }
        });

        // Show more / Show less for long tool descriptions
        $('.lumen-desc-toggle').off('click').on('click', function() {
            const $wrap = $(this).closest('.lumen-tool-description-wrap');
            const expanded = $wrap.toggleClass('expanded').hasClass('expanded');
            $(this)
                .text(expanded ? 'Show less' : 'Show more')
                .attr('aria-expanded', expanded ? 'true' : 'false');
        });

        // Add toggle handlers
        $('.lumen-tool-toggle').off('change').on('change', function() {
            const toolName = $(this).data('tool');
            const isEnabled = $(this).is(':checked');
            ns.toggleTool(toolName, isEnabled);
        });

        // Add settings button handlers
        $('.lumen-tool-settings-btn').off('click').on('click', function() {
            const toolName = $(this).data('tool');
            ns.toggleConfigPanel(toolName);
        });

        // Add role mode change handlers
        $('.lumen-role-mode-select').off('change').on('change', function() {
            const toolName = $(this).data('tool');
            const mode = $(this).val();
            const rolesSection = $(`.lumen-roles-section[data-tool="${toolName}"]`);
            if (mode === 'Restrict to Listed Roles') {
                rolesSection.show();
            } else {
                rolesSection.hide();
            }
        });

        // Add role button handlers
        $('.lumen-add-role-btn').not('.lumen-add-user-btn').off('click').on('click', function() {
            const toolName = $(this).data('tool');
            ns.showAddRoleDialog(toolName);
        });

        // Add / remove user handlers
        $('.lumen-add-user-btn').off('click').on('click', function() {
            ns.showAddUserDialog($(this).data('tool'));
        });
        $('.remove-user').off('click').on('click', function() {
            ns.removeUser($(this).data('tool'), String($(this).data('user')));
        });

        // Remove role handlers
        $('.remove-role').off('click').on('click', function() {
            const toolName = $(this).data('tool');
            const role = $(this).data('role');
            ns.removeRole(toolName, role);
        });

        // Cancel button handlers
        $('.lumen-config-cancel').off('click').on('click', function() {
            const toolName = $(this).data('tool');
            // Put back the roles and users the card had when it was opened: adding or removing
            // one changes ns.toolsData, which the next Save would send
            const saved = ns.state.savedAccess?.[toolName];
            const tool = ns.toolsData.find(t => t.name === toolName);
            if (saved && tool) {
                tool.role_access = saved.role_access;
                tool.user_access = saved.user_access;
            }
            ns.toggleConfigPanel(toolName, false);
            // Re-render to reset any unsaved changes
            ns.renderToolsList();
        });

        // Save button handlers
        $('.lumen-config-save').off('click').on('click', function() {
            const toolName = $(this).data('tool');
            ns.saveToolConfig(toolName);
        });
    };

    // Toggle config panel visibility
    ns.toggleConfigPanel = function(toolName, forceState) {
        const panel = $(`#config-panel-${toolName}`);
        const btn = $(`.lumen-tool-settings-btn[data-tool="${toolName}"]`);

        if (forceState === false || (forceState === undefined && panel.hasClass('open'))) {
            panel.removeClass('open');
            btn.removeClass('active');
            delete ns.state.openConfigPanels[toolName];
            delete ns.state.savedAccess?.[toolName];
        } else {
            panel.addClass('open');
            btn.addClass('active');
            ns.state.openConfigPanels[toolName] = true;
            ns.saveAccessCopy(toolName);
            // Load roles if not already loaded
            if (ns.state.availableRoles.length === 0) {
                ns.loadAvailableRoles();
            }
        }
    };

    // A copy of a tool's roles and users as they are now, for Cancel to put back
    ns.saveAccessCopy = function(toolName) {
        const tool = ns.toolsData.find(t => t.name === toolName);
        ns.state.savedAccess = ns.state.savedAccess || {};
        ns.state.savedAccess[toolName] = {
            role_access: JSON.parse(JSON.stringify(tool?.role_access || [])),
            user_access: JSON.parse(JSON.stringify(tool?.user_access || []))
        };
    };

    // Load available roles
    // Returns a Promise so callers can chain on it; resolves even on failure.
    ns.loadAvailableRoles = function() {
        return new Promise(function(resolve) {
            frappe.call({
                method: "lumen_assistant.api.admin_api.get_available_roles",
                callback: function(response) {
                    if (response.message && response.message.success) {
                        ns.state.availableRoles = response.message.roles;
                    }
                    resolve();
                },
                error: function() { resolve(); }
            });
        });
    };

    // Show add role dialog
    ns.showAddRoleDialog = function(toolName) {
        const tool = ns.toolsData.find(t => t.name === toolName);
        const existingRoles = (tool?.role_access || []).map(r => r.role);
        const availableRoles = ns.state.availableRoles.filter(r => !existingRoles.includes(r.name));

        if (availableRoles.length === 0) {
            frappe.show_alert({
                message: 'All available roles have been added',
                indicator: 'orange'
            });
            return;
        }

        const dialog = new frappe.ui.Dialog({
            title: 'Add Role',
            fields: [
                {
                    fieldname: 'role',
                    fieldtype: 'Select',
                    label: 'Role',
                    options: availableRoles.map(r => r.name).join('\n'),
                    reqd: 1
                }
            ],
            primary_action_label: 'Add',
            primary_action: function(values) {
                ns.addRole(toolName, values.role);
                dialog.hide();
            }
        });
        dialog.show();
    };

    // Add role to tool
    ns.addRole = function(toolName, role) {
        const tool = ns.toolsData.find(t => t.name === toolName);
        if (!tool.role_access) {
            tool.role_access = [];
        }
        tool.role_access.push({ role: role, allow_access: 1 });

        // Re-render the role tags
        const container = $(`#role-tags-${toolName}`);
        const addBtn = container.find('.lumen-add-role-btn');
        addBtn.before(`
            <span class="lumen-role-tag" data-role="${role}">
                ${role}
                <button type="button" class="lumen-role-remove-btn" aria-label="Remove role ${frappe.utils.escape_html(role)}" data-tool="${toolName}" data-role="${role}">
                    ${ns.icon('x', { className: 'remove-role', attrs: `data-tool="${toolName}" data-role="${role}"` })}
                </button>
            </span>
        `);

        // Re-attach remove handler
        container.find(`.remove-role[data-role="${role}"]`).off('click').on('click', function() {
            ns.removeRole(toolName, role);
        });
    };

    // Remove role from tool
    ns.removeRole = function(toolName, role) {
        const tool = ns.toolsData.find(t => t.name === toolName);
        if (tool && tool.role_access) {
            tool.role_access = tool.role_access.filter(r => r.role !== role);
        }
        $(`#role-tags-${toolName} .lumen-role-tag[data-role="${role}"]`).remove();
    };

    // One user's tag on a tool's card, like a role's
    ns.userTagHtml = function(toolName, user) {
        const safe = frappe.utils.escape_html(user);
        return `<span class="lumen-role-tag" data-user="${safe}">
            ${safe}
            <button type="button" class="lumen-role-remove-btn" aria-label="${__('Remove user {0}', [safe])}" data-tool="${toolName}" data-user="${safe}">
                ${ns.icon('x', { className: 'remove-user', attrs: `data-tool="${toolName}" data-user="${safe}"` })}
            </button>
        </span>`;
    };

    // Show add user dialog: any enabled desk user not listed yet
    ns.showAddUserDialog = function(toolName) {
        const tool = ns.toolsData.find(t => t.name === toolName);
        const existingUsers = (tool?.user_access || []).map(u => u.user);
        const dialog = new frappe.ui.Dialog({
            title: __('Add User'),
            fields: [
                {
                    fieldname: 'user',
                    fieldtype: 'Link',
                    options: 'User',
                    label: __('User'),
                    reqd: 1,
                    get_query: () => ({
                        filters: {
                            enabled: 1,
                            user_type: 'System User',
                            name: ['not in', ['Administrator', 'Guest'].concat(existingUsers)]
                        }
                    })
                }
            ],
            primary_action_label: __('Add'),
            primary_action: function(values) {
                if (!existingUsers.includes(values.user)) {
                    ns.addUser(toolName, values.user);
                }
                dialog.hide();
            }
        });
        dialog.show();
    };

    // Add user to tool
    ns.addUser = function(toolName, user) {
        const tool = ns.toolsData.find(t => t.name === toolName);
        if (!tool.user_access) {
            tool.user_access = [];
        }
        tool.user_access.push({ user: user, allow_access: 1 });

        const container = $(`#user-tags-${toolName}`);
        container.find('.lumen-add-user-btn').before(ns.userTagHtml(toolName, user));
        container.find('.remove-user').last().off('click').on('click', function() {
            ns.removeUser(toolName, user);
        });
    };

    // Remove user from tool
    ns.removeUser = function(toolName, user) {
        const tool = ns.toolsData.find(t => t.name === toolName);
        if (tool && tool.user_access) {
            tool.user_access = tool.user_access.filter(u => u.user !== user);
        }
        $(`#user-tags-${toolName} .lumen-role-tag`).filter(function() {
            return $(this).attr('data-user') === user;
        }).remove();
    };

    // Save tool configuration
    ns.saveToolConfig = function(toolName) {
        const tool = ns.toolsData.find(t => t.name === toolName);
        const panel = $(`#config-panel-${toolName}`);

        const roleAccessMode = panel.find('.lumen-role-mode-select').val();
        const category = panel.find('.lumen-category-select').val();
        const roles = tool.role_access || [];
        const users = tool.user_access || [];

        // Show saving state
        const saveBtn = panel.find('.lumen-config-save');
        saveBtn.prop('disabled', true).html(`${ns.icon('loader-circle', { spin: true })} Saving...`);

        // Update role access first
        frappe.call({
            method: "lumen_assistant.api.admin_api.update_tool_role_access",
            args: {
                tool_name: toolName,
                role_access_mode: roleAccessMode,
                roles: roles,
                users: users
            },
            callback: function(response) {
                if (response.message && response.message.success) {
                    // The roles and users are stored now: if the category update fails and the
                    // panel stays open, Cancel must put back these, not the ones it opened with
                    ns.saveAccessCopy(toolName);
                    // Now update category
                    frappe.call({
                        method: "lumen_assistant.api.admin_api.update_tool_category",
                        args: {
                            tool_name: toolName,
                            category: category,
                            override: true
                        },
                        callback: function(catResponse) {
                            if (catResponse.message && catResponse.message.success) {
                                frappe.show_alert({
                                    message: 'Tool configuration saved',
                                    indicator: 'green'
                                });

                                // Update local data
                                tool.role_access_mode = roleAccessMode;
                                tool.category = category;

                                // Close panel and refresh
                                ns.toggleConfigPanel(toolName, false);
                                ns.loadToolsView();
                            } else {
                                frappe.show_alert({
                                    message: catResponse.message?.message || 'Failed to update category',
                                    indicator: 'red'
                                });
                            }
                        },
                        always: function() {
                            saveBtn.prop('disabled', false).html('Save Changes');
                        }
                    });
                } else {
                    frappe.show_alert({
                        message: response.message?.message || 'Failed to save configuration',
                        indicator: 'red'
                    });
                    saveBtn.prop('disabled', false).html('Save Changes');
                }
            },
            error: function() {
                frappe.show_alert({
                    message: 'Error saving configuration',
                    indicator: 'red'
                });
                saveBtn.prop('disabled', false).html('Save Changes');
            }
        });
    };

    // Toggle plugin enabled/disabled with race condition prevention
    ns.togglePlugin = function(pluginName, enabled) {
        const stateKey = `plugin_${pluginName}`;

        // Prevent duplicate toggle
        if (ns.state.toggleInProgress[stateKey]) {
            return;
        }

        // Mark as in progress
        ns.state.toggleInProgress[stateKey] = true;
        ns.state.autoRefreshEnabled = false;

        // Update UI to show in-progress state
        const checkbox = $(`.lumen-plugin-toggle[data-plugin="${pluginName}"]`);
        const originalState = !enabled;  // Original state is opposite of what we're trying to set
        checkbox.prop('disabled', true);
        checkbox.closest('.lumen-plugin-item').addClass('toggle-in-progress');

        frappe.call({
            method: "lumen_assistant.api.admin_api.toggle_plugin",
            args: {
                plugin_name: pluginName,
                enable: enabled
            },
            callback: function(response) {
                if (response.message && response.message.success) {
                    frappe.show_alert({
                        message: response.message.message,
                        indicator: enabled ? 'green' : 'orange'
                    });
                    // Update stats only (not full reload to prevent visual glitch)
                    ns.loadStats();
                } else {
                    // Reset checkbox to original state on error
                    checkbox.prop('checked', originalState);
                    frappe.show_alert({
                        message: response.message?.message || 'Unknown error',
                        indicator: 'red'
                    });
                }
            },
            error: function() {
                // Reset checkbox to original state on error
                checkbox.prop('checked', originalState);
                frappe.show_alert({
                    message: 'Error toggling plugin',
                    indicator: 'red'
                });
            },
            always: function() {
                // Clear in-progress state
                delete ns.state.toggleInProgress[stateKey];
                ns.state.autoRefreshEnabled = true;

                // Re-enable checkbox and remove in-progress styling
                checkbox.prop('disabled', false);
                checkbox.closest('.lumen-plugin-item').removeClass('toggle-in-progress');
            }
        });
    };

    // Toggle individual tool enabled/disabled
    ns.toggleTool = function(toolName, enabled) {
        const stateKey = `tool_${toolName}`;

        // Prevent duplicate toggle
        if (ns.state.toggleInProgress[stateKey]) {
            return;
        }

        // Mark as in progress
        ns.state.toggleInProgress[stateKey] = true;
        ns.state.autoRefreshEnabled = false;

        // Update UI to show in-progress state
        const checkbox = $(`.lumen-tool-toggle[data-tool="${toolName}"]`);
        const originalState = !enabled;
        checkbox.prop('disabled', true);
        checkbox.closest('.lumen-tool-item-detailed').addClass('toggle-in-progress');

        frappe.call({
            method: "lumen_assistant.api.admin_api.toggle_tool",
            args: {
                tool_name: toolName,
                enabled: enabled ? 1 : 0
            },
            callback: function(response) {
                if (response.message && response.message.success) {
                    frappe.show_alert({
                        message: response.message.message,
                        indicator: enabled ? 'green' : 'orange'
                    });
                    // Update local data
                    const tool = ns.toolsData.find(t => t.name === toolName);
                    if (tool) {
                        tool.tool_enabled = enabled;
                        tool.effectively_enabled = tool.plugin_enabled && enabled;
                    }
                    ns.loadStats();
                } else {
                    // Reset checkbox to original state on error
                    checkbox.prop('checked', originalState);
                    frappe.show_alert({
                        message: response.message?.message || 'Unknown error',
                        indicator: 'red'
                    });
                }
            },
            error: function() {
                // Reset checkbox to original state on error
                checkbox.prop('checked', originalState);
                frappe.show_alert({
                    message: 'Error toggling tool',
                    indicator: 'red'
                });
            },
            always: function() {
                // Clear in-progress state
                delete ns.state.toggleInProgress[stateKey];
                ns.state.autoRefreshEnabled = true;

                // Re-enable checkbox and remove in-progress styling
                checkbox.prop('disabled', false);
                checkbox.closest('.lumen-tool-item-detailed').removeClass('toggle-in-progress');
            }
        });
    };

    // Load recent activity
    ns.loadRecentActivity = function() {
        frappe.call({
            method: "lumen_assistant.api.admin_api.get_usage_statistics",
            callback: function(response) {
                if (response.message && response.message.success) {
                    const activities = response.message.data.recent_activity || [];
                    if (activities.length > 0) {
                        const tableHtml = `
                            <table class="lumen-table">
                                <thead>
                                    <tr>
                                        <th>Action</th>
                                        <th>Tool</th>
                                        <th>User</th>
                                        <th>Status</th>
                                        <th>Time</th>
                                    </tr>
                                </thead>
                                <tbody>
                                    ${activities.slice(0, 5).map(a => {
                                        const ok = a.status === 'Success';
                                        const icon = ok ? 'circle-check' : 'circle-x';
                                        return `
                                        <tr>
                                            <td>${frappe.utils.escape_html(a.action)}</td>
                                            <td>${frappe.utils.escape_html(a.tool_name || '-')}</td>
                                            <td>${frappe.utils.escape_html(a.user)}</td>
                                            <td>
                                                <span class="indicator-pill ${ok ? 'green' : 'red'}">
                                                    ${ns.icon(icon)}
                                                    ${frappe.utils.escape_html(a.status)}
                                                </span>
                                            </td>
                                            <td style="color: var(--text-muted);">
                                                ${frappe.datetime.str_to_user(a.timestamp)}
                                            </td>
                                        </tr>
                                    `;}).join('')}
                                </tbody>
                            </table>
                        `;
                        $('#recent-activity').html(tableHtml);
                    } else {
                        $('#recent-activity').html(`
                            <div class="lumen-empty-state lumen-empty-state--compact">
                                ${ns.icon('history')}
                                <div class="lumen-empty-title">No activity yet</div>
                                <div class="lumen-empty-subtitle">Tool calls will appear here.</div>
                            </div>
                        `);
                    }
                }
            },
            error: function() {
                $('#recent-activity').html('<div style="padding: 20px; text-align: center; color: var(--red-500);">Failed to load activity</div>');
            }
        });
    };

    // Bulk toggle by category function
    // Count tools that match the current bulk filter (category + plugin)
    ns.countBulkScope = function(category, plugin) {
        if (!ns.toolsData) return 0;
        return ns.toolsData.filter(t => {
            if (category && t.category !== category) return false;
            if (plugin && t.plugin_name !== plugin) return false;
            return true;
        }).length;
    };

    // Update the "Will affect N tools" hint and toggle button disabled state.
    // Scope reads from the unified filter bar (category + plugin).
    ns.updateBulkScopeCount = function() {
        const category = $('#category-filter').val();
        const plugin = $('#plugin-filter').val();
        const n = ns.countBulkScope(category, plugin);
        const $hint = $('#bulk-scope-count');
        if (n === 0) {
            $hint.text('No tools match');
        } else {
            $hint.text(`${n} tool${n === 1 ? '' : 's'} match`);
        }
        $('#bulk-enable-btn, #bulk-disable-btn').prop('disabled', n === 0);
    };

    ns.bulkToggleByCategory = function(category, plugin, enabled) {
        const actionText = enabled ? 'enable' : 'disable';
        const n = ns.countBulkScope(category, plugin);

        const doBulk = function() {
            ns._performBulkToggle(category, plugin, enabled);
        };

        if (!enabled && n > 0) {
            frappe.confirm(
                `Disable ${n} tool${n === 1 ? '' : 's'}? Users will no longer be able to invoke ${n === 1 ? 'it' : 'them'} via MCP.`,
                doBulk
            );
        } else {
            doBulk();
        }
    };

    ns._performBulkToggle = function(category, plugin, enabled) {
        const actionText = enabled ? 'enable' : 'disable';

        // Disable buttons during operation
        $('#bulk-enable-btn, #bulk-disable-btn').prop('disabled', true);
        const btn = enabled ? $('#bulk-enable-btn') : $('#bulk-disable-btn');
        const originalHtml = btn.html();
        btn.html(`${ns.icon('loader-circle', { spin: true })} ${enabled ? 'Enabling' : 'Disabling'}...`);

        frappe.call({
            method: "lumen_assistant.api.admin_api.bulk_toggle_tools_by_category",
            args: {
                category: category || null,
                plugin_name: plugin || null,
                enabled: enabled
            },
            callback: function(response) {
                if (response.message && response.message.success) {
                    frappe.show_alert({
                        message: response.message.message,
                        indicator: enabled ? 'green' : 'orange'
                    });
                    // Refresh the tools list
                    ns.loadToolsView();
                    ns.loadStats();
                } else {
                    frappe.show_alert({
                        message: response.message?.message || `Failed to ${actionText} tools`,
                        indicator: 'red'
                    });
                }
            },
            error: function() {
                frappe.show_alert({
                    message: `Error: Failed to ${actionText} tools`,
                    indicator: 'red'
                });
            },
            always: function() {
                // Re-enable buttons (will be re-evaluated by updateBulkScopeCount)
                $('#bulk-enable-btn, #bulk-disable-btn').prop('disabled', false);
                if (typeof ns.updateBulkScopeCount === 'function') {
                    ns.updateBulkScopeCount();
                }
                btn.html(originalHtml);
            }
        });
    };
})();
