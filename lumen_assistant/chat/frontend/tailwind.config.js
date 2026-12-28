/** @type {import('tailwindcss').Config} */
export default {
	content: ["./index.html", "./src/**/*.{vue,js,ts,jsx,tsx}"],
	darkMode: ["class", '[data-theme="dark"]'],
	theme: {
		extend: {
			colors: {
				// ---- Lumen tokens (canonical) ----
				"lumen-bg": "var(--lumen-bg)",
				"lumen-surface": "var(--lumen-surface)",
				"lumen-subtle": "var(--lumen-subtle)",
				"lumen-border": "var(--lumen-border)",
				"lumen-border-hover": "var(--lumen-border-hover)",
				"lumen-text": "var(--lumen-text)",
				"lumen-text-secondary": "var(--lumen-text-secondary)",
				"lumen-text-muted": "var(--lumen-text-muted)",
				"lumen-accent": "var(--lumen-accent)",
				"lumen-accent-hover": "var(--lumen-accent-hover)",
				"lumen-accent-soft": "var(--lumen-accent-soft)",
				"lumen-gold": "var(--lumen-gold)",
				"lumen-gold-soft": "var(--lumen-gold-soft)",
				"lumen-success": "var(--lumen-success)",
				"lumen-warning": "var(--lumen-warning)",
				"lumen-danger": "var(--lumen-danger)",

				// ---- primary aliased to brand accent (drops sky-blue scale) ----
				primary: {
					DEFAULT: "var(--lumen-accent)",
					50: "var(--lumen-accent-soft)",
					500: "var(--lumen-accent)",
					600: "var(--lumen-accent)",
					700: "var(--lumen-accent-hover)",
					hover: "var(--lumen-accent-hover)",
				},

			},

			// Workspace spacing scale
			spacing: {
				// Lumen 4px scale (§2.3)
				"lumen-1": "4px",
				"lumen-2": "8px",
				"lumen-3": "12px",
				"lumen-4": "16px",
				"lumen-6": "24px",
				"lumen-8": "32px",
				"lumen-12": "48px",
				// legacy aliases (kept; map onto the same scale)
				xs: "4px",
				sm: "8px",
				md: "16px",
				lg: "24px",
				xl: "32px",
				"2xl": "48px",
				// layout metrics (Lumen tokens)
				nav: "var(--lumen-nav-width)",
				"nav-collapsed": "var(--lumen-nav-collapsed-width)",
				topbar: "var(--lumen-topbar-height)",
			},

			// Border radius from design system
			borderRadius: {
				sm: "6px",
				md: "8px",
				lg: "10px",
				xl: "12px",
				"2xl": "14px",
			},

			// Box shadows from design system
			boxShadow: {
				sm: "0 1px 2px 0 rgb(0 0 0 / 0.05)",
				md: "0 4px 6px -1px rgb(0 0 0 / 0.1), 0 2px 4px -2px rgb(0 0 0 / 0.1)",
				lg: "0 10px 15px -3px rgb(0 0 0 / 0.1), 0 4px 6px -4px rgb(0 0 0 / 0.1)",
				message: "0 1px 3px 0 rgb(0 0 0 / 0.05)",
			},

			// Centered chat reading column (Lumen §3.1)
			maxWidth: {
				"lumen-read": "var(--lumen-read-width)",
			},

			// Font family
			fontFamily: {
				sans: ["Inter", "-apple-system", "BlinkMacSystemFont", "Segoe UI", "Roboto", "sans-serif"],
				serif: ["Source Serif 4", "Georgia", "Times New Roman", "serif"],
				mono: ["ui-monospace", "SF Mono", "SFMono-Regular", "Menlo", "Monaco", "Cascadia Code", "Roboto Mono", "Consolas", "monospace"],
				"lumen-ui": "var(--lumen-font-ui)",
				"lumen-display": "var(--lumen-font-display)",
				"lumen-mono": "var(--lumen-font-mono)",
			},

			// Animations
			animation: {
				float: "float 3s ease-in-out infinite",
				"pulse-slow": "pulse 3s ease-in-out infinite",
				blink: "blink 0.8s infinite",
				"fade-in-up": "fade-in-up 0.3s ease-out",
				"slide-down": "slide-down 0.3s ease-out",
				"thinking-pulse": "thinking-pulse 1.4s ease-in-out infinite",
				"loading-bounce": "loading-bounce 1.4s ease-in-out infinite",
			},

			keyframes: {
				float: {
					"0%, 100%": { transform: "translateY(0)" },
					"50%": { transform: "translateY(-5px)" },
				},
				blink: {
					"0%, 100%": { opacity: "1" },
					"50%": { opacity: "0" },
				},
				"fade-in-up": {
					from: { opacity: "0", transform: "translateY(10px)" },
					to: { opacity: "1", transform: "translateY(0)" },
				},
				"slide-down": {
					from: { opacity: "0", maxHeight: "0", transform: "translateY(-5px)" },
					to: { opacity: "1", maxHeight: "500px", transform: "translateY(0)" },
				},
				"thinking-pulse": {
					"0%, 80%, 100%": { opacity: "0.3", transform: "scale(0.8)" },
					"40%": { opacity: "1", transform: "scale(1)" },
				},
				"loading-bounce": {
					"0%, 80%, 100%": { transform: "scale(0)" },
					"40%": { transform: "scale(1)" },
				},
			},

			// Z-index scale
			zIndex: {
				dropdown: "1000",
				sticky: "1020",
				fixed: "1030",
				"modal-backdrop": "1040",
				modal: "1050",
				popover: "1060",
				tooltip: "1070",
			},
		},
	},
	plugins: [],
};
