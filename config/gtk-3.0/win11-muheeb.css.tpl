/* ==========================================================================
   Windows 11 Pro (Multi-Accent Mica Edition: Green / Blue / Red / Black)
   Clean Authentic Windows 11 Styling for Explorer, Transparent Selection & Menus
   ========================================================================== */

/* --- 1. TRANSPARENT WINDOWS 11 DESKTOP & EXPLORER RUBBERBAND SELECTION --- */
rubberband,
.rubberband,
XfdesktopIconView.rubberband,
XfdesktopIconView.view.rubberband,
XfdesktopIconView.view .rubberband,
window.thunar rubberband,
window.thunar .rubberband,
.content-view rubberband,
.content-view .rubberband,
treeview.view.rubberband,
treeview.view rubberband,
iconview.view.rubberband,
flowbox rubberband {
    background-color: rgba(__ACCENT_RGB__, 0.14);
    border: 1px solid rgba(__ACCENT_BRIGHT_RGB__, 0.78);
    border-radius: 3px;
    box-shadow: none;
}

/* --- 2. THUNAR FILE EXPLORER — CLEAN WINDOWS 11 EXPLORER --- */
window.thunar {
    background-color: __THUNAR_BG__;
    color: __TEXT__;
    font-size: 10.5pt;
}

window.thunar toolbar,
window.thunar #location-toolbar {
    background-color: __THUNAR_BAR__;
    border-bottom: 1px solid rgba(__ACCENT_BRIGHT_RGB__, 0.16);
    padding: 6px 10px;
    min-height: 46px;
}

window.thunar toolbar button {
    border-radius: 6px;
    min-width: 34px;
    min-height: 34px;
    margin: 0 3px;
    background: transparent;
    border: 1px solid transparent;
    color: __TEXT__;
}

window.thunar toolbar button:hover {
    background-color: rgba(__ACCENT_BRIGHT_RGB__, 0.15);
    border-color: rgba(__ACCENT_BRIGHT_RGB__, 0.26);
}

window.thunar toolbar entry {
    background-color: __MENU_BG__;
    border: 1px solid rgba(__ACCENT_BRIGHT_RGB__, 0.24);
    border-bottom: 2px solid __ACCENT_DARK__;
    border-radius: 6px;
    min-height: 34px;
    padding: 0 14px;
    margin: 0 8px;
    color: __TEXT__;
    caret-color: __ACCENT_BRIGHT__;
}

window.thunar toolbar entry:focus {
    background-color: __THUNAR_BG__;
    border-color: rgba(__ACCENT_BRIGHT_RGB__, 0.45);
    border-bottom: 2px solid __ACCENT_BRIGHT__;
}

window.thunar scrolledwindow.sidebar,
window.thunar .sidebar {
    background-color: __THUNAR_SIDE__;
    border-right: 1px solid rgba(__ACCENT_BRIGHT_RGB__, 0.14);
}

window.thunar .sidebar treeview.view {
    background-color: transparent;
    color: __TEXT__;
    padding: 6px 8px;
}

window.thunar .sidebar treeview.view:hover {
    background-color: rgba(__ACCENT_BRIGHT_RGB__, 0.10);
    border-radius: 6px;
}

window.thunar .sidebar treeview.view:selected {
    background-color: rgba(__ACCENT_DARK_RGB__, 0.30);
    color: #FFFFFF;
    border-left: 3px solid __ACCENT_BRIGHT__;
}

window.thunar scrolledwindow.standard-view,
window.thunar .standard-view,
window.thunar exo-icon-view.view,
window.thunar treeview.view {
    background-color: __THUNAR_VIEW__;
    color: __TEXT__;
}

window.thunar exo-icon-view.view:selected,
window.thunar .standard-view *:selected {
    background-color: rgba(__ACCENT_RGB__, 0.24);
    border: 1px solid __ACCENT_BRIGHT__;
    border-radius: 6px;
    color: #FFFFFF;
}

window.thunar statusbar {
    background-color: __THUNAR_BAR__;
    border-top: 1px solid rgba(__ACCENT_BRIGHT_RGB__, 0.16);
    color: __MUTED__;
    min-height: 36px;
    padding: 3px 12px;
}

/* --- 3. WINDOWS 11 TOAST NOTIFICATIONS --- */
#XfceNotifyWindow {
    background-color: __MENU_BG__;
    border: 1px solid rgba(__ACCENT_BRIGHT_RGB__, 0.38);
    border-radius: 10px;
    color: __TEXT__;
}

#XfceNotifyWindow label#summary {
    font-weight: 700;
    color: __ACCENT_BRIGHT__;
}

/* --- 4. DESKTOP ICON LABELS --- */
XfdesktopIconView.view {
    background: transparent;
    color: __TEXT__;
    border-radius: 6px;
}

XfdesktopIconView.view:active,
XfdesktopIconView.view:selected {
    background-color: rgba(__ACCENT_RGB__, 0.22);
    border: 1px solid rgba(__ACCENT_BRIGHT_RGB__, 0.52);
    border-radius: 6px;
}

XfdesktopIconView.view .label {
    text-shadow: 0 1px 3px rgba(0, 0, 0, 0.94);
}

/* --- 5. CONTEXT MENUS --- */
menu,
.menu,
.context-menu {
    background-color: __MENU_BG__;
    border: 1px solid rgba(__ACCENT_BRIGHT_RGB__, 0.26);
    border-radius: 8px;
    padding: 6px;
    color: __TEXT__;
}

menuitem {
    border-radius: 5px;
    padding: 7px 12px;
}

menuitem:hover {
    background-color: rgba(__ACCENT_RGB__, 0.25);
    color: #FFFFFF;
}
