// lumen_admin_utils.js
// Utility functions for Lumen Admin page (renderMarkdown, etc.)
// Extracted from lumen_admin.js lines 8-35

(function() {
    const ns = frappe.lumen_admin;

    // Lucide-style 24×24 stroke paths. Both Frappe v15 and v16 get inline SVG.
    const ICON_PATHS = {
        'arrow-right': ['M5 12h14', 'm12 5 7 7-7 7'],
        'book': ['M4 19.5A2.5 2.5 0 0 1 6.5 17H20', 'M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z'],
        'box': ['M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z', 'M3.27 6.96 12 12.01l8.73-5.05', 'M12 22.08V12'],
        'chart-line': ['M3 3v18h18', 'm19 9-5 5-4-4-3 3'],
        'check': ['M20 6 9 17l-5-5'],
        'circle-alert': ['M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20z', 'M12 8v4', 'M12 16h.01'],
        'circle-check': ['M22 11.08V12a10 10 0 1 1-5.93-9.14', 'm9 11 3 3L22 4'],
        'circle-user': ['M18 20a6 6 0 0 0-12 0', 'M12 14a4 4 0 1 0 0-8 4 4 0 0 0 0 8z', 'M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20z'],
        'circle-x': ['M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20z', 'm15 9-6 6', 'm9 9 6 6'],
        'clock': ['M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20z', 'M12 6v6l4 2'],
        'cloud': ['M17.5 19H9a7 7 0 1 1 6.71-9h1.79a4.5 4.5 0 1 1 0 9Z'],
        'copy': ['M8 8h12v12H8z', 'M4 16V4h12'],
        'external-link': ['M15 3h6v6', 'M10 14 21 3', 'M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6'],
        'eye': ['M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7-10-7-10-7Z', 'M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z'],
        'file-image': ['M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z', 'M14 2v6h6', 'm10 13-2 2 4 4 6-6'],
        'file-text': ['M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z', 'M14 2v6h6', 'M16 13H8', 'M16 17H8', 'M10 9H8'],
        'folder': ['M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z'],
        'graduation-cap': ['M22 10v6', 'M2 10l10-5 10 5-10 5z', 'M6 12v5c3 3 9 3 12 0v-5'],
        'history': ['M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8', 'M3 3v5h5', 'M12 7v5l4 2'],
        'key-round': ['M2 18v3c0 .6.4 1 1 1h4v-3h3v-3h2l1.4-1.4a6.5 6.5 0 1 0-4-4Z', 'M16.5 7.5h.01'],
        'layout-grid': ['M3 3h7v7H3z', 'M14 3h7v7h-7z', 'M14 14h7v7h-7z', 'M3 14h7v7H3z'],
        'loader-circle': ['M21 12a9 9 0 1 1-6.219-8.56'],
        'lock': ['M7 11V7a5 5 0 0 1 10 0v4', 'M5 11h14v10H5z'],
        'messages-square': ['M14 9a2 2 0 0 1-2 2H6l-4 4V4a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2z', 'M18 9h2a2 2 0 0 1 2 2v11l-4-4h-6a2 2 0 0 1-2-2v-1'],
        'play': ['m6 3 14 9-14 9V3z'],
        'plus': ['M5 12h14', 'M12 5v14'],
        'power': ['M12 2v10', 'M18.4 6.6a9 9 0 1 1-12.77.04'],
        'refresh-cw': ['M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8', 'M21 3v5h-5', 'M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16', 'M8 16H3v5'],
        'search': ['M21 21l-4.3-4.3', 'M11 19a8 8 0 1 0 0-16 8 8 0 0 0 0 16z'],
        'server': ['M2 4h20v6H2z', 'M2 14h20v6H2z', 'M6 7h.01', 'M6 17h.01'],
        'settings': ['M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z', 'M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z'],
        'settings-2': ['M20 7h-9', 'M14 17H5', 'M17 17a3 3 0 1 0 0-6 3 3 0 0 0 0 6z', 'M7 7a3 3 0 1 0 0-6 3 3 0 0 0 0 6z'],
        'shield': ['M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z'],
        'sliders-horizontal': ['M21 4H14', 'M10 4H3', 'M21 12h-9', 'M8 12H3', 'M21 20h-5', 'M12 20H3', 'M14 2v4', 'M8 10v4', 'M16 18v4'],
        'square': ['M3 3h18v18H3z'],
        'wrench': ['M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z'],
        'x': ['M18 6 6 18', 'M6 6l12 12'],
        'zap': ['M4 14a1 1 0 0 1-.78-1.63l9.9-10.2a.5.5 0 0 1 .86.46l-1.92 6.02A1 1 0 0 0 13.5 10H20a1 1 0 0 1 .78 1.63l-9.9 10.2a.5.5 0 0 1-.86-.46l1.92-6.02A1 1 0 0 0 10.5 14z'],
        'circle': ['M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20z'],
    };

    // Return icon markup. `opts.spin` animates it; `opts.className` and `opts.attrs`
    // (already-escaped attribute string) land on the outer element so click targets
    // such as `.remove-role` keep working.
    ns.icon = function(name, opts = {}) {
        const classes = ['lumen-icon', opts.spin ? 'lumen-icon-spin' : '', opts.className || '']
            .filter(Boolean).join(' ');
        const attrs = opts.attrs ? ` ${opts.attrs}` : '';
        const paths = ICON_PATHS[name] || ICON_PATHS.circle;
        const size = opts.size === 'md' ? 16 : 14;
        const inner = paths.map((d) => `<path d="${d}"/>`).join('');
        return `<svg class="${classes} icon-sm" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"${attrs} aria-hidden="true">${inner}</svg>`;
    };

    // Render markdown with proper table support.
    // frappe.markdown() uses showdown but its whitespace preprocessing
    // can break table syntax, and the default converter has tables disabled.
    // We use a dedicated converter instance with tables enabled.
    let _lumenMarkdownConverter = null;

    ns.renderMarkdown = function(text) {
        if (!text) return '';
        if (!_lumenMarkdownConverter) {
            // Initialize frappe's converter so we can access the showdown lib
            if (!frappe.md2html) frappe.markdown('');
            if (frappe.md2html) {
                const Showdown = frappe.md2html.constructor;
                _lumenMarkdownConverter = new Showdown({
                    tables: true,
                    ghCodeBlocks: true,
                    strikethrough: true,
                    tasklists: true,
                    encodeEmails: true,
                    ellipsis: true,
                });
            }
        }
        if (_lumenMarkdownConverter) {
            return _lumenMarkdownConverter.makeHtml(text);
        }
        // Fallback
        return `<pre>${frappe.utils.escape_html(text)}</pre>`;
    };

    // Wrap occurrences of `query` in `text` with <mark>. Both inputs are escaped
    // so the result is safe to inject as innerHTML.
    ns.highlight = function(text, query) {
        const safe = frappe.utils.escape_html(text || '');
        if (!query) return safe;
        const needle = String(query).trim();
        if (!needle) return safe;
        const re = new RegExp(needle.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'gi');
        return safe.replace(re, m => `<mark class="lumen-hl">${m}</mark>`);
    };

    // Skeleton loader card HTML helper. `rows` controls how many placeholders.
    ns.skeletonCards = function(rows) {
        const n = rows || 4;
        let out = '<div class="lumen-skeleton-wrap">';
        for (let i = 0; i < n; i++) {
            out += `
                <div class="lumen-skeleton-card">
                    <div class="lumen-skeleton-line lumen-skeleton-line--title"></div>
                    <div class="lumen-skeleton-line lumen-skeleton-line--body"></div>
                    <div class="lumen-skeleton-line lumen-skeleton-line--body short"></div>
                </div>
            `;
        }
        out += '</div>';
        return out;
    };
})();
