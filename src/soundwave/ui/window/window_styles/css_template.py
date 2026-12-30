"""Plantilla CSS principal de la aplicación Soundwave (Glassmorphism + Dynamic Accent)."""

APP_CSS_TEMPLATE = """
        @define-color accent_bg_color ACCENT_HEX_PLACEHOLDER;
        @define-color accent_color ACCENT_HEX_PLACEHOLDER;
        @define-color accent_fg_color ACCENT_ON_PLACEHOLDER;
        @define-color accent_on_color ACCENT_ON_PLACEHOLDER;
        @define-color accent_hover_color ACCENT_HOVER_PLACEHOLDER;
        @define-color accent_shadow_30 ACCENT_SHADOW_30_PLACEHOLDER;
        @define-color accent_shadow_40 ACCENT_SHADOW_40_PLACEHOLDER;
        @define-color accent_shadow_45 ACCENT_SHADOW_45_PLACEHOLDER;

        /* ── Window-wide blurred glassmorphism backdrop ─────────────────── */
        .app-bg-image {
            filter: blur(42px);
        }
        .app-bg-dimmer {
            background-color: alpha(@window_bg_color, 0.76);
            background-image: linear-gradient(
                160deg,
                alpha(@accent_bg_color, 0.08) 0%,
                alpha(@window_bg_color, 0.15) 45%,
                alpha(@window_bg_color, 0.45) 100%
            );
            transition: background-color 0.35s ease;
        }

        window,
        window.background,
        window-content {
            background-color: @window_bg_color;
        }

        scrolledwindow,
        viewport,
        stack,
        listview,
        listbox,
        flowbox,
        toolbarview,
        .navigation-sidebar {
            background-color: transparent;
            background: transparent;
        }

        /* ── HeaderBar & Pill SearchEntry ───────────────────────────────── */
        .green-deck-header {
            background: transparent;
            background-color: alpha(@window_bg_color, 0.22);
            border-bottom: 1px solid alpha(currentColor, 0.07);
            box-shadow: none;
            min-height: 48px;
        }
        .green-deck-header .title {
            font-weight: 800;
            letter-spacing: -0.2px;
        }
        .green-deck-header button.flat,
        .green-deck-header menubutton > button {
            border-radius: 9999px;
            transition: background-color 0.18s ease, transform 0.18s ease;
        }
        .green-deck-header button.flat:hover,
        .green-deck-header menubutton > button:hover {
            background-color: alpha(currentColor, 0.09);
        }
        .navbar-playlist-btn {
            border-radius: 9999px;
            padding: 4px 12px;
            min-height: 30px;
            font-size: 12.5px;
            font-weight: 700;
            background-color: alpha(@accent_bg_color, 0.16);
            border: 1px solid alpha(@accent_bg_color, 0.35);
            color: @window_fg_color;
            transition: background-color 0.18s ease, transform 0.18s ease;
        }
        .navbar-playlist-btn:hover {
            background-color: alpha(@accent_bg_color, 0.28);
            transform: translateY(-1px);
        }
        .song-context-box {
            padding: 4px;
        }
        .song-context-item {
            border-radius: 9px;
            padding: 7px 10px;
            font-size: 13px;
            font-weight: 600;
        }
        .playlist-modal-entry {
            min-height: 38px;
            border-radius: 11px;
            padding: 0 12px;
            background-color: alpha(currentColor, 0.055);
            border: 1px solid alpha(currentColor, 0.11);
        }
        .playlist-modal-entry:focus-within {
            border-color: alpha(@accent_bg_color, 0.65);
            box-shadow: 0 0 0 2px alpha(@accent_bg_color, 0.16);
        }
        .playlist-target-banner {
            border-radius: 13px;
            padding: 11px 14px;
            background-color: alpha(@accent_bg_color, 0.11);
            border: 1px solid alpha(@accent_bg_color, 0.24);
        }
        .playlist-picker-row {
            border-radius: 12px;
            padding: 8px 10px;
            background-color: alpha(currentColor, 0.035);
            border: 1px solid alpha(currentColor, 0.07);
            transition: background-color 0.15s ease;
        }
        .playlist-picker-row:hover {
            background-color: alpha(currentColor, 0.065);
        }
        .song-track-num {
            font-size: 12px;
            font-weight: 700;
            font-feature-settings: "tnum";
            color: alpha(currentColor, 0.48);
        }
        .album-disc-header {
            font-size: 11px;
            font-weight: 800;
            letter-spacing: 1.2px;
            color: @accent_bg_color;
            padding: 12px 14px 4px 14px;
        }
        .playlist-drag-handle {
            color: alpha(currentColor, 0.40);
        }
        .playlist-reorder-btn {
            min-width: 28px;
            min-height: 28px;
            padding: 0;
        }

        searchentry,
        .pill-search-entry {
            border-radius: 9999px;
            background-color: alpha(currentColor, 0.065);
            border: 1px solid alpha(currentColor, 0.10);
            padding: 4px 12px;
            min-height: 30px;
            box-shadow: inset 0 1px 2px rgba(0, 0, 0, 0.12);
            transition: background-color 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease;
        }
        searchentry:hover,
        .pill-search-entry:hover {
            background-color: alpha(currentColor, 0.09);
            border-color: alpha(currentColor, 0.16);
        }
        searchentry:focus-within,
        .pill-search-entry:focus-within {
            background-color: alpha(@window_bg_color, 0.65);
            border-color: alpha(@accent_bg_color, 0.65);
            box-shadow: 0 0 0 3px alpha(@accent_bg_color, 0.18);
        }

        /* ── Left Navigation Sidebar ────────────────────────────────────── */
        .navigation-sidebar {
            border-right: 1px solid alpha(currentColor, 0.08);
        }
        .sidebar-bg-dimmer {
            background-color: alpha(@window_bg_color, 0.42);
        }
        .navigation-sidebar headerbar {
            background: none;
            background-color: transparent;
            border-bottom: 1px solid alpha(currentColor, 0.06);
            box-shadow: none;
            min-height: 48px;
        }
        .sidebar-brand-title {
            font-size: 16px;
            font-weight: 800;
            letter-spacing: -0.3px;
        }
        .sidebar-section-label {
            font-size: 10px;
            font-weight: 800;
            letter-spacing: 1.3px;
            color: alpha(currentColor, 0.44);
            margin-top: 14px;
            margin-bottom: 4px;
            margin-left: 18px;
            margin-right: 12px;
        }
        .sidebar-section-first {
            margin-top: 10px;
        }
        .sidebar-list {
            padding: 4px 0 12px 0;
        }
        .sidebar-row {
            border-radius: 10px;
            margin: 2px 10px;
            padding: 5px 10px;
            min-height: 38px;
            transition: background-color 0.18s ease, color 0.18s ease;
        }
        .sidebar-row:hover {
            background-color: alpha(currentColor, 0.065);
        }
        .sidebar-row:selected {
            background-color: alpha(@accent_bg_color, 0.16);
            box-shadow: inset 3px 0 0 @accent_bg_color;
            color: @window_fg_color;
            font-weight: 700;
        }
        .sidebar-row:selected label {
            color: @window_fg_color;
        }
        .sidebar-row:selected image {
            color: @accent_bg_color;
        }
        .sidebar-badge {
            font-size: 11px;
            font-weight: 700;
            font-feature-settings: "tnum";
            padding: 2px 8px;
            border-radius: 9999px;
            background-color: alpha(currentColor, 0.08);
            color: alpha(currentColor, 0.70);
        }
        .sidebar-row:selected .sidebar-badge {
            background-color: alpha(@accent_bg_color, 0.24);
            color: @window_fg_color;
        }

        /* ── Bottom Frosted PlayerBar Dock ──────────────────────────────── */
        .player-bar {
            background-color: transparent;
            background: transparent;
            border-top: 1px solid alpha(currentColor, 0.10);
            padding: 10px 20px;
        }
        .player-bar-bg-dimmer {
            background-color: alpha(@window_bg_color, 0.62);
            background-image: linear-gradient(
                to bottom,
                alpha(currentColor, 0.03) 0%,
                transparent 100%
            );
        }
        .player-bar box,
        .player-bar centerbox,
        .player-bar overlay,
        .player-bar label {
            background-color: transparent;
            background: transparent;
        }
        .player-bar-art {
            min-width: 52px;
            min-height: 52px;
            border-radius: 10px;
            box-shadow: 0 6px 18px rgba(0, 0, 0, 0.36);
            background-color: alpha(currentColor, 0.08);
            transition: transform 0.2s ease, box-shadow 0.2s ease;
        }
        .player-bar-art:hover {
            transform: scale(1.04);
            box-shadow: 0 8px 22px rgba(0, 0, 0, 0.48);
        }
        .player-bar-art-fallback {
            border-radius: 10px;
            background-color: alpha(@accent_bg_color, 0.14);
            color: @accent_bg_color;
        }
        .player-bar-title {
            font-size: 14px;
            font-weight: 700;
        }
        .player-bar-artist {
            font-size: 12px;
            color: alpha(currentColor, 0.65);
        }
        .player-time-label {
            font-size: 11px;
            font-weight: 600;
            font-feature-settings: "tnum";
            color: alpha(currentColor, 0.60);
            min-width: 34px;
        }

        .player-bar button.flat {
            background-color: transparent;
            background: transparent;
            border: none;
            box-shadow: none;
            color: alpha(currentColor, 0.82);
            border-radius: 9999px;
            min-width: 34px;
            min-height: 34px;
            transition: background-color 0.18s ease, color 0.18s ease, transform 0.18s ease;
        }
        .player-bar button.flat:hover {
            background-color: alpha(currentColor, 0.09);
            color: currentColor;
            transform: scale(1.06);
        }

        /* High-specificity primary Play/Pause circular CTA */
        .player-bar button.play-button-main,
        button.play-button-main {
            background-color: @accent_bg_color;
            background: @accent_bg_color;
            color: @accent_on_color;
            border-radius: 9999px;
            border: none;
            min-width: 42px;
            min-height: 42px;
            padding: 0;
            box-shadow: 0 4px 16px @accent_shadow_40;
            transition: background-color 0.18s ease, transform 0.18s ease, box-shadow 0.18s ease;
        }
        .player-bar button.play-button-main image,
        button.play-button-main image {
            color: @accent_on_color;
        }
        .player-bar button.play-button-main:hover,
        button.play-button-main:hover {
            transform: scale(1.08);
            background-color: @accent_hover_color;
            background: @accent_hover_color;
            box-shadow: 0 6px 22px @accent_shadow_45;
        }

        .player-bar togglebutton {
            background-color: transparent;
            background: transparent;
            border: none;
            box-shadow: none;
            color: alpha(currentColor, 0.85);
            transition: all 0.2s ease;
        }
        .player-bar togglebutton:hover {
            background-color: alpha(currentColor, 0.08);
            color: currentColor;
        }
        .player-bar togglebutton:checked {
            background-color: alpha(@accent_bg_color, 0.18);
            color: @accent_bg_color;
            border: none;
            box-shadow: none;
        }

        /* ── Popovers & Dropdown Menus ──────────────────────────────────── */
        popover {
            padding: 0;
            background: transparent;
        }
        popover > contents,
        popover.menu > contents,
        dropdown > popover > contents {
            background-color: alpha(@window_bg_color, 0.90);
            border: 1px solid alpha(@accent_bg_color, 0.26);
            border-radius: 14px;
            box-shadow: 0 14px 36px rgba(0, 0, 0, 0.48), 0 0 0 1px alpha(currentColor, 0.06);
            padding: 6px;
        }
        .popover-blur-container {
            border-radius: 12px;
        }
        popover button.flat {
            border-radius: 8px;
            padding: 6px 12px;
            transition: all 0.15s ease;
        }
        popover button.flat:hover {
            background-color: alpha(@accent_bg_color, 0.16);
            color: @accent_bg_color;
        }

        /* ── Album, Artist & Genre Grids ────────────────────────────────── */
        .album-grid, .artist-grid {
            margin: 18px;
        }
        .album-grid flowboxchild, .artist-grid flowboxchild {
            min-width: 156px;
            padding: 6px;
            border-radius: 16px;
            border: 1px solid transparent;
            transition: background-color 0.2s ease, border-color 0.2s ease, transform 0.2s ease;
        }
        .album-grid flowboxchild:hover, .artist-grid flowboxchild:hover {
            background-color: alpha(currentColor, 0.055);
            border-color: alpha(currentColor, 0.08);
        }
        .album-card, .artist-card {
            min-width: 144px;
            padding: 10px 8px;
            background-color: transparent;
        }
        .album-card avatar, .artist-card avatar {
            transition: transform 0.22s ease, box-shadow 0.22s ease;
            box-shadow: 0 6px 18px rgba(0, 0, 0, 0.34);
            border-radius: 9999px;
        }
        .album-card:hover avatar, .artist-card:hover avatar {
            transform: scale(1.04);
            box-shadow: 0 10px 26px rgba(0, 0, 0, 0.48);
        }
        .album-cover-clip {
            border-radius: 12px;
            box-shadow: 0 6px 18px rgba(0, 0, 0, 0.34);
            transition: transform 0.22s ease, box-shadow 0.22s ease;
        }
        .album-card:hover .album-cover-clip {
            transform: scale(1.04);
            box-shadow: 0 12px 26px rgba(0, 0, 0, 0.48);
        }
        .album-cover-container, .album-fallback-square {
            min-width: 132px;
            min-height: 132px;
            border-radius: 12px;
        }
        .album-fallback-square {
            color: #ffffff;
            font-weight: 800;
            font-size: 28px;
        }
        .album-list-thumb {
            border-radius: 6px;
        }
        .album-list-thumb-fallback {
            color: #ffffff;
            border-radius: 6px;
            font-weight: bold;
            font-size: 14px;
        }
        .album-card-title, .artist-card-name {
            font-weight: 700;
            font-size: 13.5px;
            margin-top: 6px;
        }
        .album-card-subtitle, .artist-card-subtitle {
            font-size: 11.5px;
            color: alpha(currentColor, 0.60);
        }
        .album-play-btn {
            background-color: @accent_bg_color;
            color: @accent_on_color;
            border-radius: 9999px;
            border: none;
            box-shadow: 0 6px 16px rgba(0, 0, 0, 0.40);
            opacity: 0.0;
            transition: opacity 0.2s ease, transform 0.2s ease, background-color 0.2s ease;
        }
        .album-play-btn image {
            color: @accent_on_color;
        }
        .album-card:hover .album-play-btn {
            opacity: 1.0;
        }
        .album-play-btn:hover {
            background-color: @accent_hover_color;
            transform: scale(1.10);
        }

        .genres-grid {
            margin: 18px;
        }
        .genres-grid flowboxchild {
            padding: 0px;
            background: none;
            border-radius: 14px;
        }
        .genre-card {
            border-radius: 14px;
            box-shadow: 0 6px 16px rgba(0, 0, 0, 0.22);
            transition: all 0.25s cubic-bezier(0.25, 0.8, 0.25, 1);
        }
        .genre-card:hover {
            transform: translateY(-4px) scale(1.02);
            box-shadow: 0 12px 26px rgba(0, 0, 0, 0.34);
        }
        .genre-card-bg-icon {
            opacity: 0.16;
            color: #ffffff;
            margin-right: -10px;
            margin-bottom: -10px;
            transition: all 0.25s ease;
        }
        .genre-card:hover .genre-card-bg-icon {
            transform: scale(1.15) rotate(-10deg);
            opacity: 0.26;
        }
        .genre-card-name {
            font-weight: 800;
            font-size: 16px;
            color: #ffffff;
            text-shadow: 0 1px 4px rgba(0, 0, 0, 0.35);
        }
        .genre-card-count {
            font-size: 12px;
            color: rgba(255, 255, 255, 0.84);
            font-weight: 600;
            text-shadow: 0 1px 2px rgba(0, 0, 0, 0.30);
        }
        .genre-card-grad-0 { background: linear-gradient(135deg, #FF512F, #DD2476); }
        .genre-card-grad-1 { background: linear-gradient(135deg, #185a9d, #3cba92); }
        .genre-card-grad-2 { background: linear-gradient(135deg, #ee0979, #ff6a00); }
        .genre-card-grad-3 { background: linear-gradient(135deg, #11998e, #38ef7d); }
        .genre-card-grad-4 { background: linear-gradient(135deg, #8A2387, #E94057, #F27121); }
        .genre-card-grad-5 { background: linear-gradient(135deg, #DA22FF, #9733EE); }
        .genre-card-grad-6 { background: linear-gradient(135deg, #00c6ff, #0072ff); }
        .genre-card-grad-7 { background: linear-gradient(135deg, #f857a6, #ff5858); }
        .genre-card-grad-8 { background: linear-gradient(135deg, #43e97b, #38f9d7); }
        .genre-card-grad-9 { background: linear-gradient(135deg, #fa709a, #fee140); }

        /* ── Song Lists & Rows ──────────────────────────────────────────── */
        .songs-list {
            background-color: alpha(@window_bg_color, 0.42);
            border-radius: 16px;
            border: 1px solid alpha(currentColor, 0.08);
            box-shadow: 0 8px 24px rgba(0, 0, 0, 0.14);
            padding: 8px;
        }

        listitem,
        listview > row,
        listbox > row,
        listboxrow,
        row,
        actionrow {
            background-color: transparent;
            background: transparent;
            border: none;
            box-shadow: none;
            color: @window_fg_color;
        }

        .song-row {
            padding: 9px 14px;
            border-radius: 10px;
            margin: 2px 4px;
            background-color: transparent;
            background: transparent;
            transition: background-color 0.16s ease;
        }
        .song-row .dim-label {
            font-feature-settings: "tnum";
        }

        listitem:hover,
        listview > row:hover,
        listbox > row:hover,
        listboxrow:hover,
        row:hover,
        actionrow:hover,
        .song-row:hover {
            background-color: alpha(currentColor, 0.07);
        }

        listitem:hover label,
        listview > row:hover label,
        listbox > row:hover label,
        row:hover label,
        actionrow:hover label,
        .song-row:hover label {
            color: @window_fg_color;
        }

        listitem .subtitle,
        listitem .dim-label,
        listview > row .subtitle,
        listview > row .dim-label,
        listbox > row .subtitle,
        listbox > row .dim-label,
        row .subtitle,
        row .dim-label,
        actionrow .subtitle,
        actionrow .dim-label,
        .song-row .subtitle,
        .song-row .dim-label {
            color: alpha(@window_fg_color, 0.62);
        }

        listitem:hover .subtitle,
        listitem:hover .dim-label,
        listview > row:hover .subtitle,
        listview > row:hover .dim-label,
        listbox > row:hover .subtitle,
        listbox > row:hover .dim-label,
        row:hover .subtitle,
        row:hover .dim-label,
        actionrow:hover .subtitle,
        actionrow:hover .dim-label,
        .song-row:hover .subtitle,
        .song-row:hover .dim-label {
            color: alpha(@window_fg_color, 0.78);
        }

        listitem:selected,
        listview > row:selected,
        listbox > row:selected,
        listboxrow:selected,
        row:selected,
        actionrow:selected,
        .song-row:selected {
            background-color: alpha(@accent_bg_color, 0.16);
            box-shadow: inset 3px 0 0 @accent_bg_color;
            color: @window_fg_color;
        }

        listitem:selected label,
        listview > row:selected label,
        listbox > row:selected label,
        row:selected label,
        actionrow:selected label,
        .song-row:selected label {
            color: @window_fg_color;
            font-weight: 700;
        }

        listitem:selected .subtitle,
        listitem:selected .dim-label,
        listview > row:selected .subtitle,
        listview > row:selected .dim-label,
        listbox > row:selected .subtitle,
        listbox > row:selected .dim-label,
        row:selected .subtitle,
        row:selected .dim-label,
        actionrow:selected .subtitle,
        actionrow:selected .dim-label,
        .song-row:selected .subtitle,
        .song-row:selected .dim-label {
            color: alpha(@window_fg_color, 0.78);
            font-weight: 500;
        }

        .now-playing-row {
            box-shadow: inset 3px 0 0 @accent_bg_color;
            background-color: alpha(@accent_bg_color, 0.10);
        }

        /* ── Sliders, Equalizer & Switches ──────────────────────────────── */
        .equalizer-slider {
            min-height: 120px;
        }
        .volume-button {
            min-width: 34px;
        }
        .green-deck-btn {
            background-color: @accent_bg_color;
            color: @accent_on_color;
            border-radius: 9999px;
            box-shadow: 0 4px 14px @accent_shadow_30;
            transition: all 0.2s ease;
        }
        .green-deck-btn:hover {
            transform: scale(1.06);
            background-color: @accent_hover_color;
        }

        scale trough {
            border: none;
            box-shadow: none;
            outline: none;
        }
        scale highlight {
            background-color: @accent_bg_color;
            border: none;
            box-shadow: none;
            outline: none;
        }
        scale slider {
            background-color: @accent_bg_color;
            border: none;
            box-shadow: 0 2px 6px @accent_shadow_40;
            outline: none;
        }
        scale.horizontal trough {
            min-height: 6px;
            border-radius: 3px;
            background-color: alpha(currentColor, 0.14);
        }
        scale.horizontal highlight {
            min-height: 6px;
            border-radius: 0;
        }
        scale.horizontal slider {
            min-height: 14px;
            min-width: 14px;
            border-radius: 50%;
        }
        scale.vertical trough {
            min-width: 6px;
            border-radius: 3px;
            background-color: alpha(currentColor, 0.14);
        }
        scale.vertical highlight {
            min-width: 6px;
            border-radius: 0;
        }
        scale.vertical slider {
            min-height: 14px;
            min-width: 14px;
            border-radius: 50%;
        }

        progressbar trough {
            min-height: 6px;
            border-radius: 3px;
        }
        progressbar progress {
            min-height: 6px;
            border-radius: 0;
        }

        .equalizer-slider trough {
            min-width: 6px;
            border-radius: 3px;
            background-color: alpha(currentColor, 0.14);
            border: none;
            box-shadow: none;
            outline: none;
        }
        .equalizer-slider highlight {
            min-width: 6px;
            border-radius: 0;
            background-color: @accent_bg_color;
            border: none;
            box-shadow: none;
            outline: none;
        }
        .equalizer-slider slider {
            min-height: 14px;
            min-width: 14px;
            border-radius: 50%;
            background-color: @accent_bg_color;
            border: none;
            box-shadow: 0 2px 6px @accent_shadow_40;
            outline: none;
        }

        .eq-curve-card {
            background-color: alpha(currentColor, 0.035);
            border-radius: 14px;
            border: 1px solid alpha(currentColor, 0.08);
            padding: 8px;
        }
        .eq-section-title {
            font-size: 15px;
            font-weight: 800;
            letter-spacing: -0.2px;
        }
        .eq-rust-badge {
            font-size: 10px;
            font-weight: 800;
            padding: 2px 8px;
            border-radius: 9999px;
            background-color: alpha(@accent_bg_color, 0.18);
            color: @accent_bg_color;
        }
        .eq-subtle-desc {
            font-size: 11.5px;
            color: alpha(currentColor, 0.54);
        }
        .eq-preset-pill > button {
            border-radius: 9999px;
            padding: 5px 14px;
            background-color: alpha(currentColor, 0.07);
            border: 1px solid alpha(currentColor, 0.11);
            font-weight: 700;
        }
        .eq-segmented-box {
            background-color: alpha(currentColor, 0.06);
            border: 1px solid alpha(currentColor, 0.09);
            border-radius: 9999px;
            padding: 2px;
        }
        .eq-seg-btn {
            border-radius: 9999px;
            padding: 3px 12px;
            min-height: 24px;
            font-size: 12px;
            font-weight: 600;
            background: transparent;
            border: none;
            box-shadow: none;
            color: alpha(currentColor, 0.65);
            transition: background-color 0.16s ease, color 0.16s ease;
        }
        .eq-seg-btn:hover {
            color: currentColor;
            background-color: alpha(currentColor, 0.06);
        }
        .eq-seg-btn.active {
            background-color: alpha(currentColor, 0.16);
            color: #ffffff;
            font-weight: 800;
        }
        .eq-faders-card,
        .eq-settings-card {
            background-color: alpha(currentColor, 0.035);
            border: 1px solid alpha(currentColor, 0.08);
            border-radius: 16px;
        }
        .eq-settings-card {
            padding: 16px 18px;
        }
        .eq-fader-val {
            font-size: 10.5px;
            font-weight: 700;
            font-feature-settings: "tnum";
            color: alpha(currentColor, 0.78);
        }
        .eq-fader-freq {
            font-size: 10.5px;
            font-weight: 600;
            font-feature-settings: "tnum";
            color: alpha(currentColor, 0.52);
        }
        .eq-row-title {
            font-size: 13.5px;
            font-weight: 700;
        }
        .eq-row-value {
            font-size: 12px;
            font-weight: 700;
            font-feature-settings: "tnum";
            color: alpha(currentColor, 0.68);
        }
        .eq-param-row {
            padding: 6px 10px;
            border-radius: 10px;
            background-color: alpha(currentColor, 0.03);
            border: 1px solid alpha(currentColor, 0.06);
        }
        .eq-col-header {
            font-size: 10.5px;
            font-weight: 800;
            letter-spacing: 0.4px;
            color: alpha(currentColor, 0.52);
        }
        .eq-num-box {
            background-color: alpha(currentColor, 0.055);
            border: 1px solid alpha(currentColor, 0.10);
            border-radius: 9px;
            padding: 1px 2px;
            transition: border-color 0.18s ease, box-shadow 0.18s ease;
        }
        .eq-num-box:focus-within {
            border-color: alpha(@accent_bg_color, 0.65);
            box-shadow: 0 0 0 2px alpha(@accent_bg_color, 0.16);
        }
        .eq-num-entry {
            background: transparent;
            background-color: transparent;
            border: none;
            outline: none;
            box-shadow: none;
            min-height: 28px;
            padding: 0 4px;
            font-weight: 700;
            font-feature-settings: "tnum";
        }
        .eq-num-step-btn {
            min-width: 24px;
            min-height: 24px;
            padding: 0;
            border-radius: 7px;
            color: alpha(currentColor, 0.68);
        }
        .eq-num-step-btn:hover {
            background-color: alpha(currentColor, 0.10);
            color: currentColor;
        }
        .eq-bottom-bar {
            padding: 12px 20px;
            background-color: alpha(@window_bg_color, 0.72);
            border-top: 1px solid alpha(currentColor, 0.09);
        }
        .eq-save-primary-btn {
            border-radius: 9999px;
            padding: 6px 18px;
            font-size: 13px;
            font-weight: 800;
            background-color: @accent_bg_color;
            color: @accent_on_color;
            border: none;
            box-shadow: 0 4px 14px @accent_shadow_30;
            transition: background-color 0.18s ease, transform 0.18s ease;
        }
        .eq-save-primary-btn image,
        .eq-save-primary-btn label {
            color: @accent_on_color;
        }
        .eq-save-primary-btn:hover {
            background-color: @accent_hover_color;
            transform: scale(1.03);
        }
        .eq-chip-btn {
            border-radius: 9999px;
            padding: 5px 14px;
            font-size: 0.85rem;
            font-weight: 600;
            background-color: alpha(currentColor, 0.06);
            border: 1px solid alpha(currentColor, 0.10);
            color: @window_fg_color;
            transition: all 0.2s ease;
        }
        .eq-chip-btn:hover {
            background-color: alpha(@accent_bg_color, 0.18);
            border-color: alpha(@accent_bg_color, 0.42);
            transform: translateY(-1px);
        }
        .eq-chip-btn.active {
            background-color: @accent_bg_color;
            color: @accent_on_color;
            font-weight: 700;
            border-color: @accent_bg_color;
            box-shadow: 0 3px 10px @accent_shadow_40;
        }

        switch {
            border: none;
            outline: none;
            box-shadow: none;
        }
        switch trough {
            border: none;
            outline: none;
            box-shadow: none;
        }
        switch:checked {
            background-color: @accent_bg_color;
        }

        /* ── Favorite Heart & Active Toggle Buttons ─────────────────────── */
        .song-fav-inactive {
            color: alpha(currentColor, 0.42);
            transition: color 0.18s ease, transform 0.18s ease;
        }
        .song-fav-inactive:hover {
            color: #ff3b5c;
            transform: scale(1.14);
        }
        .song-fav-active {
            color: #ff3b5c;
            transition: color 0.18s ease, transform 0.18s ease;
        }
        .song-fav-active:hover {
            color: #ff5c77;
            transform: scale(1.14);
        }

        button.player-btn-active,
        button.flat.player-btn-active,
        .player-bar button.player-btn-active,
        .player-bar button.flat.player-btn-active {
            background-color: alpha(@accent_bg_color, 0.20);
            background: alpha(@accent_bg_color, 0.20);
            color: @accent_bg_color;
            border-radius: 9999px;
            font-weight: 700;
            box-shadow: inset 0 0 0 1px alpha(@accent_bg_color, 0.38);
            transition: all 0.18s ease;
        }
        button.player-btn-active image,
        button.flat.player-btn-active image,
        .player-bar button.player-btn-active image,
        .player-bar button.flat.player-btn-active image,
        button.player-btn-active label,
        button.flat.player-btn-active label {
            color: @accent_bg_color;
        }
        button.player-btn-active:hover,
        button.flat.player-btn-active:hover,
        .player-bar button.player-btn-active:hover,
        .player-bar button.flat.player-btn-active:hover {
            background-color: alpha(@accent_bg_color, 0.30);
            background: alpha(@accent_bg_color, 0.30);
            color: @accent_bg_color;
            transform: scale(1.08);
        }

        /* ── Album Details Hero Header ──────────────────────────────────── */
        .album-details-hero {
            border-radius: 18px;
            padding: 24px;
            background-color: alpha(@window_bg_color, 0.45);
            background-image: linear-gradient(
                135deg,
                alpha(@accent_bg_color, 0.14) 0%,
                alpha(@window_bg_color, 0.20) 100%
            );
            border: 1px solid alpha(currentColor, 0.09);
            box-shadow: 0 10px 30px rgba(0, 0, 0, 0.20);
            margin-bottom: 12px;
        }
        .album-details-cover {
            border-radius: 14px;
            box-shadow: 0 14px 34px rgba(0, 0, 0, 0.42);
        }
        .album-details-cover-fallback {
            border-radius: 14px;
            box-shadow: 0 14px 34px rgba(0, 0, 0, 0.42);
            color: #ffffff;
            font-weight: 800;
            font-size: 19px;
            background-color: alpha(@accent_bg_color, 0.16);
        }
        .album-details-header {
            padding: 20px 24px;
        }
        .album-details-type {
            font-size: 10.5px;
            font-weight: 800;
            letter-spacing: 1.4px;
            color: @accent_bg_color;
        }
        .album-details-title {
            font-size: 30px;
            font-weight: 800;
            margin: 2px 0;
            letter-spacing: -0.4px;
        }
        .album-details-artist {
            font-size: 15px;
            font-weight: 700;
            color: alpha(currentColor, 0.88);
        }
        .album-details-meta {
            font-size: 12.5px;
            color: alpha(currentColor, 0.56);
            margin-top: 2px;
        }
        .audio-info-label {
            font-size: 10px;
            color: alpha(currentColor, 0.55);
            font-weight: 700;
            margin-top: 2px;
            margin-bottom: 2px;
        }
        .audio-quality-inline {
            border-radius: 9999px;
            padding: 3px 10px;
            background-color: alpha(currentColor, 0.065);
            border: 1px solid alpha(currentColor, 0.10);
        }
        .audio-quality-inline .audio-quality-label {
            font-size: 11px;
            font-weight: 700;
            letter-spacing: 0.2px;
            font-feature-settings: "tnum";
            color: alpha(currentColor, 0.78);
        }

        /* ── Right-hand Editorial Blurred Lyrics Side Panel ─────────────── */
        .lyrics-side-panel {
            min-width: 280px;
            background-color: rgba(14, 14, 18, 0.80);
            box-shadow: inset 1px 0 0 rgba(255, 255, 255, 0.08), -14px 0 34px rgba(0, 0, 0, 0.36);
        }
        .lyrics-panel-header {
            padding: 10px 14px 4px 24px;
        }
        .lyrics-badge {
            font-size: 10.5px;
            font-weight: 700;
            letter-spacing: 0.3px;
            padding: 2px 9px;
            border-radius: 9999px;
            background-color: rgba(255, 255, 255, 0.10);
            color: rgba(255, 255, 255, 0.72);
        }
        .lyrics-icon-btn {
            color: rgba(255, 255, 255, 0.68);
        }
        .lyrics-icon-btn:hover {
            color: #ffffff;
            background-color: rgba(255, 255, 255, 0.10);
        }
        .lyrics-floating-btn {
            min-width: 40px;
            min-height: 40px;
            padding: 0;
            border-radius: 9999px;
            background-color: rgba(255, 255, 255, 0.11);
            border: 1px solid rgba(255, 255, 255, 0.16);
            color: rgba(255, 255, 255, 0.88);
            box-shadow: 0 6px 18px rgba(0, 0, 0, 0.36);
            transition: background-color 0.18s ease, transform 0.18s ease;
        }
        .lyrics-floating-btn:hover {
            background-color: rgba(255, 255, 255, 0.20);
            color: #ffffff;
            transform: scale(1.06);
        }
        .lyrics-placeholder {
            font-size: 15px;
            font-weight: 700;
            color: rgba(255, 255, 255, 0.46);
        }
        .lyrics-side-panel flowboxchild {
            padding: 4px 6px;
            border-radius: 12px;
            background: transparent;
        }
        .lyrics-side-panel flowboxchild:hover {
            background-color: rgba(255, 255, 255, 0.04);
        }
        .lyrics-line {
            font-size: 25px;
            font-weight: 800;
            letter-spacing: -0.4px;
            color: #ffffff;
            padding: 2px 2px;
            transition: color 0.24s ease, opacity 0.24s ease;
        }
        .lyrics-line-active {
            font-size: 27px;
            font-weight: 800;
            color: #ffffff;
            filter: none;
            opacity: 1.0;
        }
        .lyrics-line-near {
            color: rgba(255, 255, 255, 0.42);
            filter: blur(1.4px);
        }
        .lyrics-line-inactive {
            color: rgba(255, 255, 255, 0.28);
            filter: blur(2.4px);
        }
        .lyrics-line-near:hover,
        .lyrics-line-inactive:hover {
            color: rgba(255, 255, 255, 0.90);
            filter: none;
        }
        .lyrics-line-static {
            font-size: 21px;
            font-weight: 700;
            color: rgba(255, 255, 255, 0.88);
            filter: none;
        }

        /* ── Playlists Grid & Random Cover Cards ────────────────────────── */
        .playlists-grid {
            margin: 18px;
        }
        .playlists-grid flowboxchild {
            min-width: 164px;
            padding: 6px;
            border-radius: 16px;
            border: 1px solid transparent;
            transition: background-color 0.2s ease, border-color 0.2s ease;
        }
        .playlists-grid flowboxchild:hover {
            background-color: alpha(currentColor, 0.055);
            border-color: alpha(currentColor, 0.08);
        }
        .playlist-card {
            min-width: 152px;
            padding: 10px 8px;
            background-color: transparent;
        }
        .playlist-cover-clip {
            border-radius: 14px;
            box-shadow: 0 8px 22px rgba(0, 0, 0, 0.38);
            transition: transform 0.22s ease, box-shadow 0.22s ease;
        }
        .playlist-card:hover .playlist-cover-clip {
            transform: scale(1.03);
            box-shadow: 0 12px 28px rgba(0, 0, 0, 0.50);
        }
        .playlist-cover-fallback {
            color: #ffffff;
            border-radius: 14px;
        }
        .playlist-icon-container {
            border-radius: 9px;
            color: #ffffff;
        }
        .playlist-icon-grad-0 { background: linear-gradient(135deg, #7F5AF0, #2CB67D); }
        .playlist-icon-grad-1 { background: linear-gradient(135deg, #FF512F, #DD2476); }
        .playlist-icon-grad-2 { background: linear-gradient(135deg, #00C6FF, #0072FF); }
        .playlist-icon-grad-3 { background: linear-gradient(135deg, #11998E, #38EF7D); }
        .playlist-icon-grad-4 { background: linear-gradient(135deg, #8E2DE2, #4A00E0); }
        .playlist-icon-grad-5 { background: linear-gradient(135deg, #F7971E, #FFD200); }
        .playlist-icon-grad-6 { background: linear-gradient(135deg, #E94057, #8A2387); }
        .playlist-icon-grad-7 { background: linear-gradient(135deg, #3A7BD5, #00D2FF); }
        .playlist-card-title {
            font-weight: 700;
            font-size: 13.5px;
            margin-top: 6px;
        }
        .playlist-card-subtitle {
            font-size: 11.5px;
            color: alpha(currentColor, 0.60);
        }
        .playlist-play-btn {
            background-color: @accent_bg_color;
            color: @accent_on_color;
            border-radius: 9999px;
            border: none;
            box-shadow: 0 6px 16px rgba(0, 0, 0, 0.44);
            opacity: 0.0;
            transition: opacity 0.2s ease, transform 0.2s ease, background-color 0.2s ease;
        }
        .playlist-play-btn image {
            color: @accent_on_color;
        }
        .playlist-card:hover .playlist-play-btn {
            opacity: 1.0;
        }
        .playlist-play-btn:hover {
            background-color: @accent_hover_color;
            transform: scale(1.08);
        }
        .playlist-delete-btn {
            background-color: rgba(18, 18, 22, 0.72);
            color: rgba(255, 255, 255, 0.88);
            border-radius: 9999px;
            border: 1px solid rgba(255, 255, 255, 0.14);
            opacity: 0.0;
            transition: opacity 0.2s ease, background-color 0.2s ease, color 0.2s ease;
        }
        .playlist-card:hover .playlist-delete-btn {
            opacity: 1.0;
        }
        .playlist-delete-btn:hover {
            background-color: rgba(224, 58, 75, 0.90);
            color: #ffffff;
        }

        /* ── Top 5-Tab Pill Navbar & Integrated Songs Filter Bar ────────── */
        .top-nav-bar {
            background-color: alpha(currentColor, 0.055);
            border: 1px solid alpha(currentColor, 0.08);
            border-radius: 9999px;
            padding: 3px;
        }
        .top-nav-pill {
            background: transparent;
            border: none;
            border-radius: 9999px;
            padding: 5px 13px;
            min-height: 26px;
            font-size: 13px;
            font-weight: 700;
            color: alpha(currentColor, 0.72);
            transition: background-color 0.18s ease, color 0.18s ease;
        }
        .top-nav-pill:hover {
            background-color: alpha(currentColor, 0.07);
            color: @window_fg_color;
        }
        .top-nav-pill.active {
            background-color: alpha(@accent_bg_color, 0.22);
            color: @window_fg_color;
            box-shadow: inset 0 0 0 1px alpha(@accent_bg_color, 0.48);
        }
        .top-nav-pill.active image {
            color: @accent_bg_color;
        }
        .top-nav-badge {
            background-color: alpha(@accent_bg_color, 0.28);
            color: @window_fg_color;
            border-radius: 9999px;
            padding: 1px 7px;
            font-size: 11px;
            font-weight: 800;
            font-feature-settings: "tnum";
        }
        .songs-filter-bar {
            margin: 10px 18px 4px 18px;
            padding: 6px 10px;
            background-color: alpha(currentColor, 0.035);
            border: 1px solid alpha(currentColor, 0.06);
            border-radius: 14px;
        }
        .songs-filter-scroll scrollbar {
            opacity: 0;
            min-height: 0;
            min-width: 0;
        }
        .filter-chip-btn,
        .filter-chip-btn > button {
            background-color: alpha(currentColor, 0.05);
            border: 1px solid alpha(currentColor, 0.07);
            border-radius: 9999px;
            padding: 4px 12px;
            min-height: 24px;
            font-size: 12.5px;
            font-weight: 700;
            color: alpha(currentColor, 0.80);
            transition: background-color 0.16s ease, border-color 0.16s ease, color 0.16s ease;
        }
        .filter-chip-btn:hover,
        .filter-chip-btn > button:hover {
            background-color: alpha(currentColor, 0.10);
            color: @window_fg_color;
        }
        .filter-chip-btn.active,
        .filter-chip-btn.active > button,
        .song-context-item.active {
            background-color: alpha(@accent_bg_color, 0.22);
            border-color: alpha(@accent_bg_color, 0.50);
            color: @window_fg_color;
        }
"""
