/* ==========================================================================
   Windows 11 Pro (Dark Green Mica Edition)
   Clean Authentic Windows 11 Styling for Explorer & Notifications
   ========================================================================== */

/* --- 1. THUNAR FILE EXPLORER — CLEAN WINDOWS 11 EXPLORER (DARK GREEN) --- */
window.thunar {
    background-color: #0E1713;
    color: #ECFDF5;
    font-size: 10.5pt;
}

window.thunar toolbar,
window.thunar #location-toolbar {
    background-color: #13201A;
    border-bottom: 1px solid rgba(52, 211, 153, 0.16);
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
    color: #D1FAE5;
}

window.thunar toolbar button:hover {
    background-color: rgba(52, 211, 153, 0.15);
    border-color: rgba(52, 211, 153, 0.25);
}

window.thunar toolbar entry {
    background-color: #1A2B23;
    border: 1px solid rgba(52, 211, 153, 0.24);
    border-bottom: 2px solid #059669;
    border-radius: 6px;
    min-height: 34px;
    padding: 0 14px;
    margin: 0 8px;
    color: #ECFDF5;
    caret-color: #34D399;
}

window.thunar toolbar entry:focus {
    background-color: #0F1A15;
    border-color: rgba(52, 211, 153, 0.45);
    border-bottom: 2px solid #34D399;
}

window.thunar scrolledwindow.sidebar,
window.thunar .sidebar {
    background-color: #101B16;
    border-right: 1px solid rgba(52, 211, 153, 0.14);
}

window.thunar .sidebar treeview.view {
    background-color: transparent;
    color: #E2F1EA;
    padding: 6px 8px;
}

window.thunar .sidebar treeview.view:hover {
    background-color: rgba(52, 211, 153, 0.10);
    border-radius: 6px;
}

window.thunar .sidebar treeview.view:selected {
    background-color: rgba(5, 150, 105, 0.30);
    color: #FFFFFF;
    border-left: 3px solid #34D399;
}

window.thunar scrolledwindow.standard-view,
window.thunar .standard-view,
window.thunar exo-icon-view.view,
window.thunar treeview.view {
    background-color: #0D1511;
    color: #ECFDF5;
}

window.thunar exo-icon-view.view:selected,
window.thunar .standard-view *:selected {
    background-color: rgba(16, 185, 129, 0.25);
    border: 1px solid #34D399;
    border-radius: 6px;
    color: #FFFFFF;
}

window.thunar statusbar {
    background-color: #121E18;
    border-top: 1px solid rgba(52, 211, 153, 0.16);
    color: #A7C4B6;
    min-height: 36px;
    padding: 3px 12px;
}

/* --- 2. WINDOWS 11 TOAST NOTIFICATIONS --- */
#XfceNotifyWindow {
    background-color: rgba(15, 25, 20, 0.97);
    border: 1px solid rgba(52, 211, 153, 0.36);
    border-radius: 10px;
    color: #ECFDF5;
}

#XfceNotifyWindow label#summary {
    font-weight: 700;
    color: #34D399;
}

/* --- 3. DESKTOP ICON LABELS --- */
XfdesktopIconView.view {
    background: transparent;
    color: #ECFDF5;
    border-radius: 6px;
}

XfdesktopIconView.view:active,
XfdesktopIconView.view:selected {
    background-color: rgba(16, 185, 129, 0.26);
    border: 1px solid rgba(52, 211, 153, 0.52);
    border-radius: 6px;
}

XfdesktopIconView.view .label {
    text-shadow: 0 1px 3px rgba(0, 0, 0, 0.94);
}

/* --- 4. CONTEXT MENUS --- */
menu,
.menu,
.context-menu {
    background-color: #14221C;
    border: 1px solid rgba(52, 211, 153, 0.26);
    border-radius: 8px;
    padding: 6px;
    color: #ECFDF5;
}

menuitem {
    border-radius: 5px;
    padding: 7px 12px;
}

menuitem:hover {
    background-color: rgba(16, 185, 129, 0.25);
    color: #FFFFFF;
}
