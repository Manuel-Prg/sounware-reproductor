"""Plantilla CSS principal de la aplicación Soundwave."""

APP_CSS_TEMPLATE = """
        @define-color accent_bg_color ACCENT_HEX_PLACEHOLDER;
        @define-color accent_color ACCENT_HEX_PLACEHOLDER;
        @define-color accent_fg_color #ffffff;
        @define-color accent_hover_color ACCENT_HOVER_PLACEHOLDER;
        @define-color accent_shadow_30 ACCENT_SHADOW_30_PLACEHOLDER;
        @define-color accent_shadow_40 ACCENT_SHADOW_40_PLACEHOLDER;
        @define-color accent_shadow_45 ACCENT_SHADOW_45_PLACEHOLDER;

        /* Window-wide blurred glassmorphism background */
        .app-bg-image {
            filter: blur(28px);
        }
        .app-bg-dimmer {
            background-color: alpha(@window_bg_color, 0.72);
            transition: background-color 0.3s ease;
        }

        /* Root window background matches theme to prevent white flashing during image texture swaps */
        window,
        window.background,
        window-content {
            background-color: @window_bg_color;
        }

        /* Transparent layout containers so blur shows smoothly across the entire UI */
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

        .navigation-sidebar {
            border-right: 1px solid alpha(currentColor, 0.08);
        }
        .sidebar-bg-dimmer {
            background-color: alpha(@window_bg_color, 0.25);
        }
        .navigation-sidebar headerbar {
            background: none;
            background-color: transparent;
            border-bottom: none;
            box-shadow: none;
        }
        .sidebar-row {
            border-radius: 6px;
            margin: 2px 8px;
            padding: 8px 12px;
            transition: all 0.2s ease;
        }
        .sidebar-row:hover {
            background-color: alpha(currentColor, 0.05);
        }
        .sidebar-row:selected {
            background-color: alpha(@accent_bg_color, 0.12);
            color: @accent_bg_color;
            font-weight: bold;
        }
        .sidebar-row:selected label,
        .sidebar-row:selected image {
            color: @accent_bg_color;
        }
        .sidebar-row:selected .dim-label {
            color: alpha(@accent_bg_color, 0.7);
        }
        .player-bar {
            background-color: transparent;
            background: transparent;
            border-top: 1px solid alpha(currentColor, 0.08);
            padding: 6px 16px;
        }
        .player-bar-bg-dimmer {
            background-color: alpha(@window_bg_color, 0.35);
        }
        .player-bar box,
        .player-bar centerbox,
        .player-bar overlay,
        .player-bar label {
            background-color: transparent;
            background: transparent;
        }
        .player-bar button {
            background-color: transparent;
            background: transparent;
            border: none;
            box-shadow: none;
        }
        .player-bar button.flat {
            background-color: transparent;
            background: transparent;
            border: none;
            box-shadow: none;
            color: alpha(currentColor, 0.85);
            transition: all 0.2s ease;
        }
        .player-bar button.flat:hover {
            background-color: alpha(currentColor, 0.08);
            color: currentColor;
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
        /* Popover & Dropdown menu blurred glassmorphism styling */
        popover {
            padding: 0;
            background: transparent;
        }
        popover > contents,
        popover.menu > contents,
        dropdown > popover > contents {
            background-color: alpha(@window_bg_color, 0.85);
            border: 1px solid alpha(@accent_bg_color, 0.28);
            border-radius: 14px;
            box-shadow: 0 12px 32px rgba(0, 0, 0, 0.45), 0 0 0 1px alpha(@accent_bg_color, 0.15);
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
            background-color: alpha(@accent_bg_color, 0.15);
            color: @accent_bg_color;
        }
        .album-grid, .artist-grid {
            margin: 16px;
        }
        .album-grid flowboxchild, .artist-grid flowboxchild {
            min-width: 140px;
            padding: 8px;
            border-radius: 12px;
            transition: background-color 0.2s ease;
        }
        .album-grid flowboxchild:hover, .artist-grid flowboxchild:hover {
            background-color: alpha(@accent_bg_color, 0.04);
        }
        .album-card, .artist-card {
            min-width: 140px;
            padding: 8px;
            background-color: transparent;
        }
        .album-card avatar, .artist-card avatar {
            transition: transform 0.2s ease, box-shadow 0.2s ease;
            box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3);
            border-radius: 9999px;
        }
        .album-card:hover avatar, .artist-card:hover avatar {
            transform: scale(1.04);
            box-shadow: 0 8px 20px rgba(0, 0, 0, 0.45);
        }
        .album-cover-container, .album-fallback-square {
            min-width: 120px;
            min-height: 120px;
            transition: transform 0.2s ease, box-shadow 0.2s ease;
            box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3);
            border-radius: 8px;
        }
        .album-fallback-square {
            color: #ffffff;
            font-weight: 800;
            font-size: 28px;
        }
        .album-list-thumb {
            border-radius: 4px;
        }
        .album-list-thumb-fallback {
            color: #ffffff;
            border-radius: 4px;
            font-weight: bold;
            font-size: 14px;
        }
        .album-card:hover .album-cover-container, .album-card:hover .album-fallback-square {
            transform: scale(1.04);
            box-shadow: 0 8px 20px rgba(0, 0, 0, 0.45);
        }
        .album-card-title, .artist-card-name {
            font-weight: bold;
            font-size: 13px;
            margin-top: 4px;
        }
        .album-card-subtitle, .artist-card-subtitle {
            font-size: 11px;
            color: alpha(currentColor, 0.6);
        }
        .album-play-btn {
            background-color: @accent_bg_color;
            color: #000000;
            border-radius: 99px;
            border: none;
            opacity: 0.0;
            transition: opacity 0.2s ease, transform 0.2s ease, background-color 0.2s ease;
        }
        .album-card:hover .album-play-btn {
            opacity: 1.0;
        }
        .album-play-btn:hover {
            background-color: @accent_hover_color;
            transform: scale(1.1);
        }
        .genres-grid {
            margin: 16px;
        }
        .genres-grid flowboxchild {
            padding: 0px;
            background: none;
            border-radius: 12px;
        }
        .genre-card {
            border-radius: 12px;
            box-shadow: 0 4px 10px rgba(0, 0, 0, 0.15);
            transition: all 0.25s cubic-bezier(0.25, 0.8, 0.25, 1);
        }
        .genre-card:hover {
            transform: translateY(-4px) scale(1.02);
            box-shadow: 0 8px 20px rgba(0, 0, 0, 0.25);
        }
        .genre-card-bg-icon {
            opacity: 0.15;
            color: #ffffff;
            margin-right: -10px;
            margin-bottom: -10px;
            transition: all 0.25s ease;
        }
        .genre-card:hover .genre-card-bg-icon {
            transform: scale(1.15) rotate(-10deg);
            opacity: 0.25;
        }
        .genre-card-name {
            font-weight: 800;
            font-size: 16px;
            color: #ffffff;
            text-shadow: 0 1px 3px rgba(0,0,0,0.3);
        }
        .genre-card-count {
            font-size: 12px;
            color: rgba(255, 255, 255, 0.8);
            font-weight: 500;
            text-shadow: 0 1px 2px rgba(0,0,0,0.3);
        }
        .genre-card-grad-0 {
            background: linear-gradient(135deg, #FF512F, #DD2476);
        }
        .genre-card-grad-1 {
            background: linear-gradient(135deg, #185a9d, #3cba92);
        }
        .genre-card-grad-2 {
            background: linear-gradient(135deg, #ee0979, #ff6a00);
        }
        .genre-card-grad-3 {
            background: linear-gradient(135deg, #11998e, #38ef7d);
        }
        .genre-card-grad-4 {
            background: linear-gradient(135deg, #8A2387, #E94057, #F27121);
        }
        .genre-card-grad-5 {
            background: linear-gradient(135deg, #DA22FF, #9733EE);
        }
        .genre-card-grad-6 {
            background: linear-gradient(135deg, #00c6ff, #0072ff);
        }
        .genre-card-grad-7 {
            background: linear-gradient(135deg, #f857a6, #ff5858);
        }
        .genre-card-grad-8 {
            background: linear-gradient(135deg, #43e97b, #38f9d7);
        }
        .genre-card-grad-9 {
            background: linear-gradient(135deg, #fa709a, #fee140);
        }

        .songs-list {
            background-color: alpha(@window_bg_color, 0.45);
            border-radius: 14px;
            border: 1px solid alpha(currentColor, 0.08);
            box-shadow: 0 4px 16px rgba(0, 0, 0, 0.12);
            padding: 6px;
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
            padding: 8px 12px;
            border-radius: 8px;
            margin: 2px 0;
            background-color: transparent;
            background: transparent;
            transition: all 0.15s ease;
        }

        listitem:hover,
        listview > row:hover,
        listbox > row:hover,
        listboxrow:hover,
        row:hover,
        actionrow:hover,
        .song-row:hover {
            background-color: alpha(currentColor, 0.08);
        }

        /* Guarantee text contrast and prevent subtitles/dim-labels from disappearing on hover */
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
            color: alpha(@window_fg_color, 0.65);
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
            color: alpha(@window_fg_color, 0.75);
        }

        /* Selection styling */
        listitem:selected,
        listview > row:selected,
        listbox > row:selected,
        listboxrow:selected,
        row:selected,
        actionrow:selected,
        .song-row:selected {
            background-color: alpha(@accent_bg_color, 0.25);
            color: @accent_bg_color;
        }

        listitem:selected label,
        listview > row:selected label,
        listbox > row:selected label,
        row:selected label,
        actionrow:selected label,
        .song-row:selected label {
            color: @accent_bg_color;
            font-weight: bold;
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
            color: alpha(@accent_bg_color, 0.85);
        }
        .equalizer-slider {
            min-height: 120px;
        }
        .volume-button {
            min-width: 32px;
        }
        .play-button-main {
            background-color: @accent_bg_color;
            color: #000000;
            border-radius: 9999px;
            box-shadow: none;
            transition: all 0.2s ease;
            padding: 0;
        }
        .play-button-main:hover {
            transform: scale(1.08);
            background-color: @accent_hover_color;
            box-shadow: 0 4px 12px @accent_shadow_45;
        }
        .green-deck-btn {
            background-color: @accent_bg_color;
            color: #000000;
            border-radius: 9999px;
            box-shadow: none;
            transition: all 0.2s ease;
        }
        .green-deck-btn:hover {
            transform: scale(1.08);
            background-color: @accent_hover_color;
        }
        .now-playing-row {
            border-left: 3px solid @accent_bg_color;
            background-color: alpha(@accent_bg_color, 0.06);
        }
        /* General Gtk.Scale overrides */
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

        /* Specific orientation styling */
        scale.horizontal trough {
            min-height: 4px;
            border-radius: 2px;
            background-color: alpha(currentColor, 0.12);
        }
        scale.horizontal highlight {
            min-height: 4px;
            border-radius: 2px;
        }
        scale.horizontal slider {
            min-height: 14px;
            min-width: 14px;
            border-radius: 50%;
        }
        scale.vertical trough {
            min-width: 4px;
            border-radius: 2px;
            background-color: alpha(currentColor, 0.12);
        }
        scale.vertical highlight {
            min-width: 4px;
            border-radius: 2px;
        }
        scale.vertical slider {
            min-height: 14px;
            min-width: 14px;
            border-radius: 50%;
        }

        /* Equalizer sliders specific overrides */
        .equalizer-slider trough {
            min-width: 4px;
            border-radius: 2px;
            background-color: alpha(currentColor, 0.12);
            border: none;
            box-shadow: none;
            outline: none;
        }
        .equalizer-slider highlight {
            min-width: 4px;
            border-radius: 2px;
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
            background-color: alpha(currentColor, 0.04);
            border-radius: 12px;
            border: 1px solid alpha(currentColor, 0.08);
            padding: 8px;
        }

        .eq-chip-btn {
            border-radius: 9999px;
            padding: 4px 12px;
            font-size: 0.85rem;
            font-weight: 500;
            background-color: alpha(currentColor, 0.06);
            border: 1px solid alpha(currentColor, 0.1);
            color: @window_fg_color;
            transition: all 0.2s ease;
        }
        .eq-chip-btn:hover {
            background-color: alpha(@accent_bg_color, 0.18);
            border-color: alpha(@accent_bg_color, 0.4);
            transform: translateY(-1px);
        }
        .eq-chip-btn.active {
            background-color: @accent_bg_color;
            color: #000000;
            font-weight: 600;
            border-color: @accent_bg_color;
            box-shadow: 0 2px 8px @accent_shadow_40;
        }

        /* General Gtk.Switch overrides */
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

        /* Favorite button heart states */
        .song-fav-inactive {
            color: alpha(currentColor, 0.4);
            transition: all 0.2s ease;
        }
        .song-fav-inactive:hover {
            color: #e01b24;
            transform: scale(1.15);
        }
        .song-fav-active {
            color: #e01b24;
            transition: all 0.2s ease;
        }
        .song-fav-active:hover {
            color: #ec2f38;
            transform: scale(1.15);
        }

        /* Player control active state (Repeat, Shuffle, etc.) */
        button.player-btn-active,
        button.flat.player-btn-active {
            background-color: @accent_bg_color;
            background: @accent_bg_color;
            color: #000000;
            border-radius: 9999px;
            font-weight: bold;
            box-shadow: 0 4px 12px @accent_shadow_45;
            transition: all 0.2s ease;
        }
        button.player-btn-active image,
        button.flat.player-btn-active image,
        button.player-btn-active label,
        button.flat.player-btn-active label {
            color: #000000;
        }
        button.player-btn-active:hover,
        button.flat.player-btn-active:hover {
            background-color: @accent_hover_color;
            background: @accent_hover_color;
            color: #000000;
            transform: scale(1.12);
        }



        /* Album details hero header view */
        .album-details-hero {
            border-radius: 16px;
            padding: 24px;
            background-color: alpha(@accent_bg_color, 0.08);
            border: 1px solid alpha(@accent_bg_color, 0.15);
            margin-bottom: 20px;
        }
        .album-details-cover {
            border-radius: 12px;
            box-shadow: 0 12px 32px rgba(0, 0, 0, 0.4);
        }
        .album-details-cover-fallback {
            border-radius: 12px;
            box-shadow: 0 12px 32px rgba(0, 0, 0, 0.4);
            color: #ffffff;
            font-weight: 800;
            font-size: 19px;
            background-color: alpha(@accent_bg_color, 0.12);
        }
        .album-details-header {
            padding: 16px 0;
            border-bottom: 1px solid alpha(currentColor, 0.08);
            margin-bottom: 16px;
        }
        .album-details-type {
            font-size: 11px;
            font-weight: bold;
            letter-spacing: 1px;
            color: alpha(currentColor, 0.6);
        }
        .album-details-title {
            font-size: 32px;
            font-weight: 800;
            margin: 4px 0;
            line-height: 1.2;
        }
        .album-details-artist {
            font-size: 16px;
            font-weight: bold;
            color: @accent_bg_color;
        }
        .album-details-meta {
            font-size: 13px;
            color: alpha(currentColor, 0.55);
            margin-top: 4px;
        }
        .audio-info-label {
            font-size: 10px;
            color: alpha(currentColor, 0.5);
            font-weight: bold;
            margin-top: 2px;
            margin-bottom: 2px;
        }
"""
