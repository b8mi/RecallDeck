import csv
import json
import os
import subprocess
import sys
import tkinter as tk
from datetime import date, datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .database import Database
from .scheduler import rating_quality


BG = "#0A1220"
PANEL = "#111D30"
PANEL_ALT = "#17263D"
PANEL_SOFT = "#1B2C45"
BORDER = "#263A55"
TEXT = "#EDF4FF"
MUTED = "#91A5C1"
BLUE = "#5B91FF"
BLUE_DARK = "#315FC4"
CYAN = "#46D5C7"
GREEN = "#43C99A"
ORANGE = "#F3B766"
RED = "#F07882"
PURPLE = "#A995FF"


class RecallDeckApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("RecallDeck")
        self.geometry("1440x900")
        self.minsize(1120, 720)
        self.configure(bg=BG)
        self.database = Database()
        self.current_page = "dashboard"
        self.current_deck_id = None
        self.active_session_id = None
        self.session_started_at = None
        self.study_queue = []
        self.study_card = None
        self.study_flipped = False
        self.card_started_at = None
        self.session_reviewed = 0
        self.session_again = 0
        self.session_correct = 0
        self.completed_summary = None
        self.library_search_var = tk.StringVar()
        self.library_deck_var = tk.StringVar()
        self.progress_deck_var = tk.StringVar(value="All decks")
        self.configure_styles()
        self.build_shell()
        self.show_page("dashboard")
        self.bind_all("<space>", self.handle_space)
        self.bind_all("<Key-1>", lambda event: self.handle_rating_key("Again"))
        self.bind_all("<Key-2>", lambda event: self.handle_rating_key("Hard"))
        self.bind_all("<Key-3>", lambda event: self.handle_rating_key("Good"))
        self.bind_all("<Key-4>", lambda event: self.handle_rating_key("Easy"))
        self.bind_all("<Control-n>", self.handle_new_card_shortcut)
        self.bind_all("<Control-f>", self.handle_search_shortcut)
        self.protocol("WM_DELETE_WINDOW", self.close_app)

    def configure_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(
            "Treeview",
            background=PANEL,
            fieldbackground=PANEL,
            foreground=TEXT,
            borderwidth=0,
            rowheight=34,
            font=("Segoe UI", 10),
        )
        style.configure(
            "Treeview.Heading",
            background=PANEL_ALT,
            foreground=MUTED,
            relief="flat",
            font=("Segoe UI Semibold", 9),
            padding=(10, 9),
        )
        style.map("Treeview", background=[("selected", "#28436B")], foreground=[("selected", TEXT)])
        style.configure(
            "TCombobox",
            fieldbackground=PANEL_ALT,
            background=PANEL_ALT,
            foreground=TEXT,
            arrowcolor=MUTED,
            bordercolor=BORDER,
            lightcolor=BORDER,
            darkcolor=BORDER,
            padding=8,
        )
        style.map(
            "TCombobox",
            fieldbackground=[("readonly", PANEL_ALT)],
            foreground=[("readonly", TEXT)],
            selectbackground=[("readonly", PANEL_ALT)],
            selectforeground=[("readonly", TEXT)],
        )
        style.configure(
            "Vertical.TScrollbar",
            background=PANEL_ALT,
            troughcolor=BG,
            bordercolor=BG,
            arrowcolor=MUTED,
        )

    def build_shell(self):
        self.header = tk.Frame(self, bg=BG, height=78)
        self.header.pack(fill="x", side="top")
        self.header.pack_propagate(False)

        brand = tk.Frame(self.header, bg=BG)
        brand.pack(side="left", padx=28, pady=16)
        mark = tk.Label(
            brand,
            text="R",
            bg=BLUE,
            fg="white",
            font=("Segoe UI Black", 17),
            width=2,
            height=1,
        )
        mark.pack(side="left", padx=(0, 12))
        brand_text = tk.Frame(brand, bg=BG)
        brand_text.pack(side="left")
        tk.Label(
            brand_text,
            text="RecallDeck",
            bg=BG,
            fg=TEXT,
            font=("Segoe UI Semibold", 16),
        ).pack(anchor="w")
        tk.Label(
            brand_text,
            text="Remember more. Review smarter.",
            bg=BG,
            fg=MUTED,
            font=("Segoe UI", 9),
        ).pack(anchor="w")

        header_right = tk.Frame(self.header, bg=BG)
        header_right.pack(side="right", padx=28)
        tk.Label(
            header_right,
            text=date.today().strftime("%A, %B %d"),
            bg=BG,
            fg=MUTED,
            font=("Segoe UI", 10),
        ).pack(side="left", padx=(0, 18))
        self.make_button(header_right, "＋  New card", self.quick_new_card, "primary").pack(side="left")

        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True)
        self.sidebar = tk.Frame(body, bg="#0D1829", width=228)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        nav_label = tk.Label(
            self.sidebar,
            text="WORKSPACE",
            bg="#0D1829",
            fg="#627894",
            font=("Segoe UI Semibold", 8),
        )
        nav_label.pack(anchor="w", padx=22, pady=(27, 12))

        self.nav_buttons = {}
        for key, label, symbol in [
            ("dashboard", "Overview", "◫"),
            ("study", "Study session", "✦"),
            ("library", "Card library", "▤"),
            ("progress", "Progress & history", "⌁"),
        ]:
            button = tk.Button(
                self.sidebar,
                text=f"  {symbol}    {label}",
                command=lambda page=key: self.show_page(page),
                anchor="w",
                bg="#0D1829",
                fg=MUTED,
                activebackground=PANEL_ALT,
                activeforeground=TEXT,
                font=("Segoe UI Semibold", 10),
                relief="flat",
                bd=0,
                padx=16,
                pady=13,
                cursor="hand2",
            )
            button.pack(fill="x", padx=10, pady=2)
            self.nav_buttons[key] = button

        tk.Frame(self.sidebar, bg=BORDER, height=1).pack(fill="x", padx=20, pady=(22, 16))
        tk.Label(
            self.sidebar,
            text="YOUR DECKS",
            bg="#0D1829",
            fg="#627894",
            font=("Segoe UI Semibold", 8),
        ).pack(anchor="w", padx=22, pady=(0, 10))
        self.sidebar_decks = tk.Frame(self.sidebar, bg="#0D1829")
        self.sidebar_decks.pack(fill="x", padx=10)

        self.sidebar_footer = tk.Frame(self.sidebar, bg="#0D1829")
        self.sidebar_footer.pack(side="bottom", fill="x", padx=20, pady=20)
        tk.Label(
            self.sidebar_footer,
            text="LOCAL DATABASE",
            bg="#0D1829",
            fg="#627894",
            font=("Segoe UI Semibold", 8),
        ).pack(anchor="w")
        tk.Label(
            self.sidebar_footer,
            text="Your cards stay on this device.",
            bg="#0D1829",
            fg=MUTED,
            font=("Segoe UI", 8),
        ).pack(anchor="w", pady=(5, 0))

        self.content = tk.Frame(body, bg=BG)
        self.content.pack(side="left", fill="both", expand=True, padx=(0, 0))

    def make_button(self, parent, text, command, kind="primary", width=None):
        palette = {
            "primary": (BLUE, "#FFFFFF", "#78A5FF"),
            "secondary": (PANEL_ALT, TEXT, PANEL_SOFT),
            "success": (GREEN, "#071A18", "#65DDB4"),
            "danger": ("#492632", "#FFB3BA", "#60313E"),
            "quiet": (BG, MUTED, PANEL_ALT),
        }
        background, foreground, active = palette.get(kind, palette["secondary"])
        button = tk.Button(
            parent,
            text=text,
            command=command,
            bg=background,
            fg=foreground,
            activebackground=active,
            activeforeground=foreground,
            font=("Segoe UI Semibold", 9),
            relief="flat",
            bd=0,
            padx=15,
            pady=9,
            cursor="hand2",
            width=width,
        )
        return button

    def make_label(self, parent, text, size=10, color=TEXT, weight="normal", **kwargs):
        return tk.Label(
            parent,
            text=text,
            bg=kwargs.pop("bg", parent.cget("bg")),
            fg=color,
            font=("Segoe UI" if weight == "normal" else "Segoe UI Semibold", size),
            **kwargs,
        )

    def panel(self, parent, padding=18, background=PANEL):
        frame = tk.Frame(parent, bg=background, highlightbackground=BORDER, highlightthickness=1)
        frame._inner_padding = padding
        return frame

    def clear_content(self):
        for child in self.content.winfo_children():
            child.destroy()

    def refresh_sidebar(self):
        for child in self.sidebar_decks.winfo_children():
            child.destroy()
        decks = self.database.get_decks()
        for deck in decks[:7]:
            row = tk.Frame(self.sidebar_decks, bg="#0D1829")
            row.pack(fill="x", pady=2)
            dot = tk.Label(row, text="●", bg="#0D1829", fg=CYAN, font=("Segoe UI", 8))
            dot.pack(side="left", padx=(10, 8))
            name = tk.Label(
                row,
                text=deck["name"],
                bg="#0D1829",
                fg=MUTED,
                font=("Segoe UI", 9),
                anchor="w",
                cursor="hand2",
            )
            name.pack(side="left", fill="x", expand=True)
            name.bind("<Button-1>", lambda event, deck_id=deck["id"]: self.open_library(deck_id))
            due = tk.Label(
                row,
                text=str(deck["due_cards"] or 0),
                bg="#0D1829",
                fg=ORANGE if deck["due_cards"] else "#627894",
                font=("Segoe UI Semibold", 8),
            )
            due.pack(side="right", padx=(4, 10))
        if not decks:
            self.make_label(self.sidebar_decks, "No decks yet", 9, MUTED, bg="#0D1829").pack(anchor="w", padx=10)

        for key, button in self.nav_buttons.items():
            if key == self.current_page:
                button.configure(bg="#1B3151", fg=TEXT)
            else:
                button.configure(bg="#0D1829", fg=MUTED)

    def show_page(self, page):
        self.current_page = page
        self.clear_content()
        self.refresh_sidebar()
        if page == "dashboard":
            self.build_dashboard()
        elif page == "study":
            self.build_study_page()
        elif page == "library":
            self.build_library()
        elif page == "progress":
            self.build_progress()
        self.refresh_sidebar()

    def page_heading(self, parent, title, subtitle, action_text=None, action=None):
        header = tk.Frame(parent, bg=BG)
        header.pack(fill="x", padx=34, pady=(30, 22))
        left = tk.Frame(header, bg=BG)
        left.pack(side="left", fill="x", expand=True)
        self.make_label(left, title, 23, TEXT, "bold").pack(anchor="w")
        self.make_label(left, subtitle, 10, MUTED).pack(anchor="w", pady=(6, 0))
        if action_text and action:
            self.make_button(header, action_text, action, "primary").pack(side="right", pady=6)
        return header

    def stat_card(self, parent, title, value, detail, accent=BLUE):
        card = self.panel(parent, 16)
        card.pack_propagate(False)
        card.configure(height=112)
        inner = tk.Frame(card, bg=PANEL)
        inner.pack(fill="both", expand=True, padx=16, pady=13)
        top = tk.Frame(inner, bg=PANEL)
        top.pack(fill="x")
        self.make_label(top, title.upper(), 8, MUTED, "bold").pack(side="left")
        tk.Label(top, text="●", bg=PANEL, fg=accent, font=("Segoe UI", 8)).pack(side="right")
        self.make_label(inner, value, 24, TEXT, "bold").pack(anchor="w", pady=(8, 0))
        self.make_label(inner, detail, 8, MUTED).pack(anchor="w", pady=(1, 0))
        return card

    def build_dashboard(self):
        self.page_heading(
            self.content,
            "Your study space",
            "A clear view of what needs attention and how your memory is progressing.",
            "＋  Create deck",
            self.deck_dialog,
        )
        stats = self.database.get_dashboard_stats()
        stat_row = tk.Frame(self.content, bg=BG)
        stat_row.pack(fill="x", padx=34)
        for index, item in enumerate(
            [
                ("Due today", str(stats["due_cards"]), "Cards ready for review", ORANGE),
                ("Total cards", str(stats["total_cards"]), "Across all your decks", BLUE),
                ("Reviewed today", str(stats["today_reviews"]), "Answers recorded today", CYAN),
                ("Recall rate", f'{stats["retention"]}%', "Successful reviews overall", GREEN),
            ]
        ):
            card = self.stat_card(stat_row, *item)
            card.pack(side="left", fill="both", expand=True, padx=(0 if index == 0 else 12, 0))

        section = tk.Frame(self.content, bg=BG)
        section.pack(fill="x", padx=34, pady=(30, 12))
        self.make_label(section, "Your decks", 15, TEXT, "bold").pack(side="left")
        self.make_label(section, "Pick up where you left off", 9, MUTED).pack(side="left", padx=12, pady=(4, 0))
        self.make_button(section, "Manage cards", lambda: self.show_page("library"), "secondary").pack(side="right")

        decks = self.database.get_decks()
        if not decks:
            empty = self.panel(self.content, 30)
            empty.pack(fill="x", padx=34, pady=(8, 0))
            self.make_label(empty, "Build your first deck", 17, TEXT, "bold", bg=PANEL).pack(pady=(22, 8))
            self.make_label(
                empty,
                "Create a deck, add a few cards, and RecallDeck will schedule your reviews.",
                10,
                MUTED,
                bg=PANEL,
            ).pack(pady=(0, 18))
            self.make_button(empty, "Create your first deck", self.deck_dialog, "primary").pack(pady=(0, 22))
        else:
            deck_grid = tk.Frame(self.content, bg=BG)
            deck_grid.pack(fill="x", padx=34)
            for index, deck in enumerate(decks):
                card = self.panel(deck_grid, 18)
                card.grid(row=index // 2, column=index % 2, sticky="nsew", padx=(0, 12 if index % 2 == 0 else 0), pady=7)
                deck_grid.grid_columnconfigure(index % 2, weight=1)
                top = tk.Frame(card, bg=PANEL)
                top.pack(fill="x")
                self.make_label(top, deck["name"], 13, TEXT, "bold", bg=PANEL).pack(side="left")
                due = deck["due_cards"] or 0
                badge_bg = "#4A3924" if due else "#1D3940"
                badge_fg = ORANGE if due else CYAN
                tk.Label(
                    top,
                    text=f"{due} due",
                    bg=badge_bg,
                    fg=badge_fg,
                    font=("Segoe UI Semibold", 8),
                    padx=9,
                    pady=4,
                ).pack(side="right")
                description = deck["description"] or "No description added."
                self.make_label(
                    card,
                    description,
                    9,
                    MUTED,
                    bg=PANEL,
                    anchor="w",
                    wraplength=460,
                ).pack(fill="x", pady=(9, 14))
                total = deck["total_cards"] or 0
                bar = tk.Canvas(card, height=5, bg=PANEL_ALT, highlightthickness=0)
                bar.pack(fill="x")
                ratio = 0 if total == 0 else min(1, due / total)
                bar.update_idletasks()
                bar.create_rectangle(0, 0, max(2, int(bar.winfo_width() * ratio)), 5, fill=ORANGE if due else CYAN, width=0)
                foot = tk.Frame(card, bg=PANEL)
                foot.pack(fill="x", pady=(13, 0))
                self.make_label(foot, f"{total} cards  ·  {due} need review", 8, MUTED, bg=PANEL).pack(side="left")
                self.make_button(
                    foot,
                    "Study",
                    lambda deck_id=deck["id"]: self.start_study(deck_id),
                    "primary",
                ).pack(side="right")
                self.make_button(
                    foot,
                    "Open",
                    lambda deck_id=deck["id"]: self.open_library(deck_id),
                    "quiet",
                ).pack(side="right", padx=(0, 7))

        lower = tk.Frame(self.content, bg=BG)
        lower.pack(fill="both", expand=True, padx=34, pady=(25, 24))
        activity = self.panel(lower, 16)
        activity.pack(side="left", fill="both", expand=True)
        self.make_label(activity, "Recent study sessions", 12, TEXT, "bold", bg=PANEL).pack(anchor="w", pady=(0, 12))
        history = self.database.get_history(limit=5)
        if not history:
            self.make_label(activity, "Your completed sessions will appear here.", 9, MUTED, bg=PANEL).pack(anchor="w", pady=8)
        else:
            for session in history:
                row = tk.Frame(activity, bg=PANEL)
                row.pack(fill="x", pady=6)
                self.make_label(row, session["deck_name"], 9, TEXT, "bold", bg=PANEL).pack(side="left")
                stamp = session["started_at"][:16].replace("T", "  ")
                self.make_label(row, stamp, 8, MUTED, bg=PANEL).pack(side="left", padx=12)
                self.make_label(
                    row,
                    f'{session["cards_reviewed"]} cards',
                    8,
                    CYAN,
                    "bold",
                    bg=PANEL,
                ).pack(side="right")
        tip = self.panel(lower, 16)
        tip.pack(side="left", fill="y", padx=(14, 0))
        tip.configure(width=260)
        tip.pack_propagate(False)
        self.make_label(tip, "A small daily habit", 12, TEXT, "bold", bg=PANEL).pack(anchor="w")
        self.make_label(
            tip,
            "Short, consistent review sessions help keep older material accessible.",
            9,
            MUTED,
            bg=PANEL,
            justify="left",
            wraplength=220,
        ).pack(anchor="w", pady=(10, 14))
        self.make_label(tip, "QUICK TIP", 8, CYAN, "bold", bg=PANEL).pack(anchor="w")
        self.make_label(
            tip,
            "Try answering before flipping the card. Active recall is the point.",
            9,
            TEXT,
            bg=PANEL,
            justify="left",
            wraplength=220,
        ).pack(anchor="w", pady=(7, 0))

    def open_library(self, deck_id):
        self.current_deck_id = deck_id
        self.show_page("library")

    def deck_dialog(self, deck_id=None):
        existing = self.database.get_deck(deck_id) if deck_id else None
        dialog = tk.Toplevel(self)
        dialog.title("Edit deck" if existing else "Create deck")
        dialog.configure(bg=PANEL)
        dialog.geometry("460x340")
        dialog.resizable(False, False)
        dialog.transient(self)
        dialog.grab_set()
        tk.Frame(dialog, bg=BLUE, height=4).pack(fill="x")
        body = tk.Frame(dialog, bg=PANEL)
        body.pack(fill="both", expand=True, padx=26, pady=24)
        self.make_label(body, "Deck name", 9, MUTED, "bold", bg=PANEL).pack(anchor="w")
        name_var = tk.StringVar(value=existing["name"] if existing else "")
        name_entry = tk.Entry(
            body,
            textvariable=name_var,
            bg=PANEL_ALT,
            fg=TEXT,
            insertbackground=TEXT,
            relief="flat",
            font=("Segoe UI", 11),
        )
        name_entry.pack(fill="x", ipady=10, pady=(7, 17))
        self.make_label(body, "Description", 9, MUTED, "bold", bg=PANEL).pack(anchor="w")
        description = tk.Text(
            body,
            height=4,
            bg=PANEL_ALT,
            fg=TEXT,
            insertbackground=TEXT,
            relief="flat",
            font=("Segoe UI", 10),
            wrap="word",
        )
        description.pack(fill="x", pady=(7, 18))
        if existing:
            description.insert("1.0", existing["description"])
        buttons = tk.Frame(body, bg=PANEL)
        buttons.pack(fill="x", side="bottom")

        def save():
            name = name_var.get().strip()
            if not name:
                messagebox.showwarning("Deck name required", "Give your deck a name before saving.", parent=dialog)
                return
            try:
                if existing:
                    self.database.update_deck(deck_id, name, description.get("1.0", "end").strip())
                else:
                    new_id = self.database.create_deck(name, description.get("1.0", "end").strip())
                    self.current_deck_id = new_id
                dialog.destroy()
                self.show_page(self.current_page)
            except Exception as error:
                messagebox.showerror("Could not save deck", str(error), parent=dialog)

        self.make_button(buttons, "Cancel", dialog.destroy, "secondary").pack(side="right")
        self.make_button(buttons, "Save deck", save, "primary").pack(side="right", padx=(0, 8))
        name_entry.focus_set()

    def quick_new_card(self):
        decks = self.database.get_decks()
        if not decks:
            self.deck_dialog()
            return
        if self.current_deck_id is None:
            self.current_deck_id = decks[0]["id"]
        self.card_dialog(self.current_deck_id)

    def build_library(self):
        self.page_heading(
            self.content,
            "Card library",
            "Create, organize, search, and maintain the cards in your decks.",
        )
        decks = self.database.get_decks()
        if not decks:
            empty = self.panel(self.content, 26)
            empty.pack(fill="x", padx=34)
            self.make_label(empty, "No decks to browse", 16, TEXT, "bold", bg=PANEL).pack(pady=(22, 8))
            self.make_label(empty, "Create a deck first, then add your flashcards.", 9, MUTED, bg=PANEL).pack(pady=(0, 18))
            self.make_button(empty, "Create deck", self.deck_dialog, "primary").pack(pady=(0, 22))
            return

        if self.current_deck_id not in [deck["id"] for deck in decks]:
            self.current_deck_id = decks[0]["id"]

        toolbar = tk.Frame(self.content, bg=BG)
        toolbar.pack(fill="x", padx=34, pady=(0, 14))
        deck_values = [deck["name"] for deck in decks]
        selected_name = next(deck["name"] for deck in decks if deck["id"] == self.current_deck_id)
        self.library_deck_var.set(selected_name)
        self.library_deck_map = {deck["name"]: deck["id"] for deck in decks}
        deck_select = ttk.Combobox(toolbar, textvariable=self.library_deck_var, values=deck_values, state="readonly", width=24)
        deck_select.pack(side="left", ipady=3)
        deck_select.bind("<<ComboboxSelected>>", self.library_deck_changed)

        search_wrap = tk.Frame(toolbar, bg=PANEL_ALT, highlightbackground=BORDER, highlightthickness=1)
        search_wrap.pack(side="left", fill="x", expand=True, padx=12)
        tk.Label(search_wrap, text="⌕", bg=PANEL_ALT, fg=MUTED, font=("Segoe UI", 15)).pack(side="left", padx=(12, 5))
        search_entry = tk.Entry(
            search_wrap,
            textvariable=self.library_search_var,
            bg=PANEL_ALT,
            fg=TEXT,
            insertbackground=TEXT,
            relief="flat",
            font=("Segoe UI", 10),
        )
        search_entry.pack(side="left", fill="x", expand=True, ipady=10, padx=(0, 10))
        search_entry.insert(0, "")
        self.library_search_entry = search_entry
        search_entry.bind("<KeyRelease>", lambda event: self.refresh_card_table())

        self.make_button(toolbar, "Import", self.import_cards, "secondary").pack(side="right", padx=(8, 0))
        self.make_button(toolbar, "Export", self.export_menu, "secondary").pack(side="right", padx=(8, 0))
        self.make_button(toolbar, "＋  Add card", self.add_library_card, "primary").pack(side="right")

        deck = self.database.get_deck(self.current_deck_id)
        summary = tk.Frame(self.content, bg=BG)
        summary.pack(fill="x", padx=34, pady=(0, 13))
        self.make_label(summary, deck["description"] or "Cards in this deck", 9, MUTED).pack(side="left")
        self.card_count_label = self.make_label(summary, "", 9, CYAN, "bold")
        self.card_count_label.pack(side="right")

        table_panel = self.panel(self.content, 12)
        table_panel.pack(fill="both", expand=True, padx=34, pady=(0, 28))
        columns = ("front", "back", "category", "tags", "due", "interval")
        self.card_tree = ttk.Treeview(table_panel, columns=columns, show="headings", selectmode="browse")
        self.card_tree.heading("front", text="FRONT")
        self.card_tree.heading("back", text="BACK")
        self.card_tree.heading("category", text="CATEGORY")
        self.card_tree.heading("tags", text="TAGS")
        self.card_tree.heading("due", text="NEXT REVIEW")
        self.card_tree.heading("interval", text="INTERVAL")
        self.card_tree.column("front", width=260, minwidth=160)
        self.card_tree.column("back", width=270, minwidth=160)
        self.card_tree.column("category", width=120, minwidth=90)
        self.card_tree.column("tags", width=160, minwidth=100)
        self.card_tree.column("due", width=120, minwidth=100, anchor="center")
        self.card_tree.column("interval", width=90, minwidth=75, anchor="center")
        scrollbar = ttk.Scrollbar(table_panel, orient="vertical", command=self.card_tree.yview)
        self.card_tree.configure(yscrollcommand=scrollbar.set)
        self.card_tree.bind("<Double-1>", lambda event: self.edit_selected_card())
        footer = tk.Frame(table_panel, bg=PANEL)
        footer.pack(fill="x", side="bottom", pady=(8, 0))
        self.make_button(footer, "Edit selected", self.edit_selected_card, "secondary").pack(side="left")
        self.make_button(footer, "Delete selected", self.delete_selected_card, "danger").pack(side="left", padx=8)
        self.make_button(footer, "Edit deck", lambda: self.deck_dialog(self.current_deck_id), "quiet").pack(side="right")
        self.make_button(footer, "Delete deck", self.delete_current_deck, "quiet").pack(side="right", padx=(0, 8))
        self.card_tree.pack(side="left", fill="both", expand=True, padx=(4, 0), pady=4)
        scrollbar.pack(side="right", fill="y", padx=(0, 4), pady=4)
        self.refresh_card_table()

    def library_deck_changed(self, event=None):
        self.current_deck_id = self.library_deck_map.get(self.library_deck_var.get())
        self.library_search_var.set("")
        self.show_page("library")

    def refresh_card_table(self):
        if not hasattr(self, "card_tree") or not self.card_tree.winfo_exists():
            return
        for item in self.card_tree.get_children():
            self.card_tree.delete(item)
        cards = self.database.get_cards(self.current_deck_id, self.library_search_var.get())
        for card in cards:
            front = card["front"].replace("\n", " ")
            back = card["back"].replace("\n", " ")
            self.card_tree.insert(
                "",
                "end",
                iid=str(card["id"]),
                values=(
                    front[:100],
                    back[:100],
                    card["category"] or "—",
                    card["tags"] or "—",
                    card["due_date"],
                    f'{card["interval_days"]}d',
                ),
            )
        self.card_count_label.configure(text=f"{len(cards)} cards shown")

    def add_library_card(self):
        self.card_dialog(self.current_deck_id)

    def card_dialog(self, deck_id, card_id=None):
        existing = self.database.get_card(card_id) if card_id else None
        dialog = tk.Toplevel(self)
        dialog.title("Edit flashcard" if existing else "New flashcard")
        dialog.configure(bg=PANEL)
        dialog.geometry("680x690")
        dialog.minsize(620, 620)
        dialog.transient(self)
        dialog.grab_set()
        tk.Frame(dialog, bg=CYAN, height=4).pack(fill="x")
        body = tk.Frame(dialog, bg=PANEL)
        body.pack(fill="both", expand=True, padx=28, pady=24)
        self.make_label(body, "Create a flashcard" if not existing else "Edit flashcard", 17, TEXT, "bold", bg=PANEL).pack(anchor="w")
        self.make_label(body, "Keep the prompt focused and the answer easy to review.", 9, MUTED, bg=PANEL).pack(anchor="w", pady=(5, 20))

        self.make_label(body, "FRONT · QUESTION OR PROMPT", 8, MUTED, "bold", bg=PANEL).pack(anchor="w")
        front = tk.Text(body, height=5, bg=PANEL_ALT, fg=TEXT, insertbackground=TEXT, relief="flat", font=("Segoe UI", 11), wrap="word", padx=12, pady=10)
        front.pack(fill="x", pady=(7, 16))
        self.make_label(body, "BACK · ANSWER OR EXPLANATION", 8, MUTED, "bold", bg=PANEL).pack(anchor="w")
        back = tk.Text(body, height=6, bg=PANEL_ALT, fg=TEXT, insertbackground=TEXT, relief="flat", font=("Segoe UI", 11), wrap="word", padx=12, pady=10)
        back.pack(fill="x", pady=(7, 16))

        meta = tk.Frame(body, bg=PANEL)
        meta.pack(fill="x")
        category_frame = tk.Frame(meta, bg=PANEL)
        category_frame.pack(side="left", fill="x", expand=True, padx=(0, 8))
        tags_frame = tk.Frame(meta, bg=PANEL)
        tags_frame.pack(side="left", fill="x", expand=True, padx=(8, 0))
        self.make_label(category_frame, "CATEGORY", 8, MUTED, "bold", bg=PANEL).pack(anchor="w")
        category_var = tk.StringVar(value=existing["category"] if existing else "")
        category_entry = tk.Entry(category_frame, textvariable=category_var, bg=PANEL_ALT, fg=TEXT, insertbackground=TEXT, relief="flat", font=("Segoe UI", 10))
        category_entry.pack(fill="x", ipady=9, pady=(7, 0))
        self.make_label(tags_frame, "TAGS · COMMA SEPARATED", 8, MUTED, "bold", bg=PANEL).pack(anchor="w")
        tags_var = tk.StringVar(value=existing["tags"] if existing else "")
        tags_entry = tk.Entry(tags_frame, textvariable=tags_var, bg=PANEL_ALT, fg=TEXT, insertbackground=TEXT, relief="flat", font=("Segoe UI", 10))
        tags_entry.pack(fill="x", ipady=9, pady=(7, 0))

        if existing:
            front.insert("1.0", existing["front"])
            back.insert("1.0", existing["back"])

        buttons = tk.Frame(body, bg=PANEL)
        buttons.pack(fill="x", side="bottom", pady=(24, 0))

        def save():
            try:
                self.database.save_card(
                    deck_id,
                    front.get("1.0", "end").strip(),
                    back.get("1.0", "end").strip(),
                    tags_var.get(),
                    category_var.get(),
                    card_id,
                )
                dialog.destroy()
                if self.current_page == "library":
                    self.refresh_card_table()
                else:
                    self.show_page("library")
            except Exception as error:
                messagebox.showerror("Could not save card", str(error), parent=dialog)

        self.make_button(buttons, "Cancel", dialog.destroy, "secondary").pack(side="right")
        self.make_button(buttons, "Save card", save, "primary").pack(side="right", padx=(0, 8))
        front.focus_set()

    def selected_card_id(self):
        if not hasattr(self, "card_tree") or not self.card_tree.winfo_exists():
            return None
        selection = self.card_tree.selection()
        return int(selection[0]) if selection else None

    def edit_selected_card(self):
        card_id = self.selected_card_id()
        if card_id is None:
            messagebox.showinfo("Select a card", "Choose a card from the table first.")
            return
        self.card_dialog(self.current_deck_id, card_id)

    def delete_selected_card(self):
        card_id = self.selected_card_id()
        if card_id is None:
            messagebox.showinfo("Select a card", "Choose a card from the table first.")
            return
        if messagebox.askyesno("Delete flashcard", "Delete this card and its review history?"):
            self.database.delete_card(card_id)
            self.refresh_card_table()
            self.refresh_sidebar()

    def delete_current_deck(self):
        deck = self.database.get_deck(self.current_deck_id)
        if deck and messagebox.askyesno(
            "Delete deck",
            f'Delete "{deck["name"]}" and all its cards, sessions, and review history?',
        ):
            self.database.delete_deck(self.current_deck_id)
            self.current_deck_id = None
            self.show_page("dashboard")

    def export_menu(self):
        menu = tk.Menu(self, tearoff=0, bg=PANEL_ALT, fg=TEXT, activebackground=BLUE, activeforeground="white")
        menu.add_command(label="Export as JSON", command=self.export_json)
        menu.add_command(label="Export as CSV", command=self.export_csv)
        try:
            menu.tk_popup(self.winfo_pointerx(), self.winfo_pointery())
        finally:
            menu.grab_release()

    def export_json(self):
        if not self.current_deck_id:
            return
        deck = self.database.get_deck(self.current_deck_id)
        path = filedialog.asksaveasfilename(
            title="Export deck as JSON",
            defaultextension=".json",
            initialfile=f'{deck["name"].replace(" ", "_")}.json',
            filetypes=[("JSON files", "*.json")],
        )
        if not path:
            return
        payload = self.database.export_deck(self.current_deck_id)
        with open(path, "w", encoding="utf-8") as file:
            json.dump(payload, file, ensure_ascii=False, indent=2)
        messagebox.showinfo("Export complete", f"Deck exported to:\n{path}")

    def export_csv(self):
        if not self.current_deck_id:
            return
        deck = self.database.get_deck(self.current_deck_id)
        path = filedialog.asksaveasfilename(
            title="Export deck as CSV",
            defaultextension=".csv",
            initialfile=f'{deck["name"].replace(" ", "_")}.csv',
            filetypes=[("CSV files", "*.csv")],
        )
        if not path:
            return
        payload = self.database.export_deck(self.current_deck_id)
        fields = [
            "front", "back", "tags", "category", "due_date", "interval_days",
            "ease_factor", "repetitions", "lapses", "last_reviewed",
        ]
        with open(path, "w", encoding="utf-8-sig", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=fields)
            writer.writeheader()
            writer.writerows(payload["cards"])
        messagebox.showinfo("Export complete", f"Deck exported to:\n{path}")

    def import_cards(self):
        if not self.current_deck_id:
            return
        path = filedialog.askopenfilename(
            title="Import cards",
            filetypes=[("RecallDeck JSON or CSV", "*.json *.csv"), ("JSON files", "*.json"), ("CSV files", "*.csv")],
        )
        if not path:
            return
        try:
            if Path(path).suffix.lower() == ".json":
                with open(path, "r", encoding="utf-8") as file:
                    payload = json.load(file)
                cards = payload.get("cards", []) if isinstance(payload, dict) else payload
            elif Path(path).suffix.lower() == ".csv":
                with open(path, "r", encoding="utf-8-sig", newline="") as file:
                    cards = list(csv.DictReader(file))
            else:
                raise ValueError("Choose a JSON or CSV file.")
            if not isinstance(cards, list):
                raise ValueError("The file does not contain a card list.")
            count = self.database.import_cards(self.current_deck_id, cards)
            self.refresh_card_table()
            self.refresh_sidebar()
            messagebox.showinfo("Import complete", f"Imported {count} valid card(s).")
        except Exception as error:
            messagebox.showerror("Import failed", str(error))

    def build_study_page(self):
        if self.active_session_id is not None:
            self.render_active_study()
            return
        self.page_heading(
            self.content,
            "Study session",
            "Review cards that are due and strengthen long-term recall.",
        )
        if self.completed_summary:
            summary = self.panel(self.content, 28)
            summary.pack(fill="x", padx=34, pady=(4, 20))
            self.make_label(summary, "Session complete", 20, TEXT, "bold", bg=PANEL).pack(anchor="w")
            self.make_label(
                summary,
                f'{self.completed_summary["reviewed"]} cards reviewed · {self.completed_summary["duration"]} · {self.completed_summary["correct"]} successful · {self.completed_summary["again"]} to revisit',
                10,
                MUTED,
                bg=PANEL,
            ).pack(anchor="w", pady=(8, 18))
            self.make_button(summary, "Back to overview", lambda: self.show_page("dashboard"), "primary").pack(anchor="w")

        decks = self.database.get_decks()
        if not decks:
            empty = self.panel(self.content, 28)
            empty.pack(fill="x", padx=34)
            self.make_label(empty, "Create a deck to begin", 16, TEXT, "bold", bg=PANEL).pack(pady=(22, 8))
            self.make_label(empty, "Your due cards will appear here when your deck is ready.", 9, MUTED, bg=PANEL).pack(pady=(0, 18))
            self.make_button(empty, "Create deck", self.deck_dialog, "primary").pack(pady=(0, 22))
            return

        chooser = self.panel(self.content, 22)
        chooser.pack(fill="x", padx=34, pady=(4, 16))
        self.make_label(chooser, "Choose a deck", 12, TEXT, "bold", bg=PANEL).pack(anchor="w")
        self.make_label(chooser, "RecallDeck only queues cards whose review date has arrived.", 9, MUTED, bg=PANEL).pack(anchor="w", pady=(5, 16))
        for deck in decks:
            row = tk.Frame(chooser, bg=PANEL_ALT)
            row.pack(fill="x", pady=5)
            left = tk.Frame(row, bg=PANEL_ALT)
            left.pack(side="left", fill="x", expand=True, padx=14, pady=11)
            self.make_label(left, deck["name"], 10, TEXT, "bold", bg=PANEL_ALT).pack(anchor="w")
            self.make_label(left, f'{deck["total_cards"]} cards · {deck["due_cards"] or 0} due', 8, MUTED, bg=PANEL_ALT).pack(anchor="w", pady=(3, 0))
            self.make_button(
                row,
                "Start review",
                lambda deck_id=deck["id"]: self.start_study(deck_id),
                "primary" if deck["due_cards"] else "secondary",
            ).pack(side="right", padx=12, pady=10)

    def start_study(self, deck_id):
        cards = list(self.database.get_due_cards(deck_id))
        if not cards:
            messagebox.showinfo("All caught up", "There are no cards due in this deck right now.")
            return
        self.completed_summary = None
        self.current_deck_id = deck_id
        self.active_session_id, self.session_started_at = self.database.start_session(deck_id)
        self.study_queue = cards
        self.study_card = self.study_queue.pop(0)
        self.study_flipped = False
        self.card_started_at = datetime.now()
        self.session_reviewed = 0
        self.session_again = 0
        self.session_correct = 0
        self.show_page("study")

    def render_active_study(self):
        deck = self.database.get_deck(self.current_deck_id)
        self.page_heading(
            self.content,
            deck["name"] if deck else "Study session",
            "Focus on the prompt, recall the answer, then rate how well you remembered.",
        )
        total = self.session_reviewed + len(self.study_queue) + 1
        completed = self.session_reviewed
        progress = tk.Frame(self.content, bg=BG)
        progress.pack(fill="x", padx=34, pady=(0, 16))
        self.make_label(progress, f"CARD {completed + 1} OF {total}", 8, MUTED, "bold").pack(side="left")
        self.make_label(progress, f"{len(self.study_queue) + 1} remaining", 8, CYAN, "bold").pack(side="right")
        track = tk.Canvas(self.content, height=5, bg=PANEL_ALT, highlightthickness=0)
        track.pack(fill="x", padx=34, pady=(0, 20))
        track.update_idletasks()
        width = track.winfo_width()
        track.create_rectangle(0, 0, width * (completed / max(1, total)), 5, fill=CYAN, width=0)

        card_shell = tk.Frame(self.content, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
        card_shell.pack(fill="both", expand=True, padx=80, pady=(0, 16))
        card_header = tk.Frame(card_shell, bg=PANEL)
        card_header.pack(fill="x", padx=28, pady=(22, 0))
        side_label = "ANSWER" if self.study_flipped else "PROMPT"
        self.make_label(card_header, side_label, 8, CYAN if self.study_flipped else BLUE, "bold", bg=PANEL).pack(side="left")
        category = self.study_card["category"] or "GENERAL"
        self.make_label(card_header, category.upper(), 8, MUTED, bg=PANEL).pack(side="right")
        if self.study_card["tags"]:
            self.make_label(card_shell, self.study_card["tags"], 8, MUTED, bg=PANEL).pack(anchor="w", padx=28, pady=(12, 0))

        content_text = self.study_card["back"] if self.study_flipped else self.study_card["front"]
        display = tk.Frame(card_shell, bg=PANEL)
        display.pack(fill="both", expand=True, padx=55, pady=22)
        text_label = tk.Label(
            display,
            text=content_text,
            bg=PANEL,
            fg=TEXT,
            font=("Segoe UI Semibold", 22 if len(content_text) < 100 else 17),
            wraplength=820,
            justify="center",
        )
        text_label.pack(expand=True, fill="both")

        controls = tk.Frame(card_shell, bg=PANEL)
        controls.pack(fill="x", padx=28, pady=(0, 25))
        if not self.study_flipped:
            self.make_button(controls, "Show answer  ·  Space", self.flip_study_card, "primary").pack()
            self.make_label(card_shell, "Think of the answer before revealing it.", 8, MUTED, bg=PANEL).pack(pady=(0, 16))
        else:
            self.make_label(controls, "How well did you remember?", 9, MUTED, bg=PANEL).pack(pady=(0, 12))
            rating_row = tk.Frame(controls, bg=PANEL)
            rating_row.pack()
            options = [
                ("1  Again", "Again", RED, "#3A202C"),
                ("2  Hard", "Hard", ORANGE, "#3C3021"),
                ("3  Good", "Good", CYAN, "#183B40"),
                ("4  Easy", "Easy", GREEN, "#1B3B35"),
            ]
            for label, rating, foreground, background in options:
                button = tk.Button(
                    rating_row,
                    text=label,
                    command=lambda value=rating: self.rate_current_card(value),
                    bg=background,
                    fg=foreground,
                    activebackground=foreground,
                    activeforeground=BG,
                    font=("Segoe UI Semibold", 10),
                    relief="flat",
                    bd=0,
                    padx=24,
                    pady=13,
                    cursor="hand2",
                )
                button.pack(side="left", padx=6)
            self.make_label(card_shell, "Keyboard: 1 Again  ·  2 Hard  ·  3 Good  ·  4 Easy", 8, MUTED, bg=PANEL).pack(pady=(0, 16))

        bottom = tk.Frame(self.content, bg=BG)
        bottom.pack(fill="x", padx=80, pady=(0, 22))
        self.make_label(bottom, f"{self.session_reviewed} reviewed this session", 8, MUTED).pack(side="left")
        self.make_label(bottom, "Space to reveal", 8, MUTED).pack(side="right")

    def flip_study_card(self):
        if self.active_session_id is None or self.study_flipped:
            return
        self.study_flipped = True
        self.render_active_study()

    def rate_current_card(self, rating):
        if self.active_session_id is None or not self.study_flipped or self.study_card is None:
            return
        quality = rating_quality(rating)
        elapsed_ms = int((datetime.now() - self.card_started_at).total_seconds() * 1000)
        self.database.review_card(
            self.study_card["id"],
            self.current_deck_id,
            self.active_session_id,
            rating,
            quality,
            elapsed_ms,
        )
        self.session_reviewed += 1
        if quality < 3:
            self.session_again += 1
        else:
            self.session_correct += 1
        if self.study_queue:
            self.study_card = self.study_queue.pop(0)
            self.study_flipped = False
            self.card_started_at = datetime.now()
            self.render_active_study()
        else:
            self.complete_study_session()

    def complete_study_session(self):
        session = self.database.finish_session(self.active_session_id, self.session_started_at)
        duration = self.format_duration(session["duration_seconds"])
        self.completed_summary = {
            "reviewed": self.session_reviewed,
            "duration": duration,
            "correct": self.session_correct,
            "again": self.session_again,
        }
        self.active_session_id = None
        self.session_started_at = None
        self.study_card = None
        self.study_queue = []
        self.refresh_sidebar()
        self.show_page("study")

    def format_duration(self, seconds):
        minutes, remaining = divmod(int(seconds), 60)
        if minutes:
            return f"{minutes}m {remaining}s"
        return f"{remaining}s"

    def handle_space(self, event=None):
        if self.current_page == "study" and self.active_session_id is not None:
            self.flip_study_card()
            return "break"
        return None

    def handle_rating_key(self, rating):
        if self.current_page == "study" and self.active_session_id is not None:
            self.rate_current_card(rating)
            return "break"
        return None

    def handle_new_card_shortcut(self, event=None):
        if self.current_page == "library":
            self.add_library_card()
            return "break"
        return None

    def handle_search_shortcut(self, event=None):
        if self.current_page == "library" and hasattr(self, "library_search_entry"):
            self.library_search_entry.focus_set()
            return "break"
        return None

    def build_progress(self):
        self.page_heading(
            self.content,
            "Progress & history",
            "Track your review rhythm, recall rate, and completed study sessions.",
        )
        decks = self.database.get_decks()
        options = ["All decks"] + [deck["name"] for deck in decks]
        selector = tk.Frame(self.content, bg=BG)
        selector.pack(fill="x", padx=34, pady=(0, 16))
        self.make_label(selector, "Showing statistics for", 9, MUTED).pack(side="left", padx=(0, 10))
        select = ttk.Combobox(selector, textvariable=self.progress_deck_var, values=options, state="readonly", width=24)
        select.pack(side="left", ipady=3)
        select.bind("<<ComboboxSelected>>", lambda event: self.refresh_progress_page())

        deck_id = None
        if self.progress_deck_var.get() != "All decks":
            deck_id = next((deck["id"] for deck in decks if deck["name"] == self.progress_deck_var.get()), None)
        stats = self.database.get_dashboard_stats(deck_id)
        stat_row = tk.Frame(self.content, bg=BG)
        stat_row.pack(fill="x", padx=34)
        for index, item in enumerate(
            [
                ("Total reviews", str(stats["total_reviews"]), "Recorded answers", BLUE),
                ("Reviewed today", str(stats["today_reviews"]), "Today's activity", CYAN),
                ("Recall rate", f'{stats["retention"]}%', "Ratings of Hard, Good, or Easy", GREEN),
                ("Cards due", str(stats["due_cards"]), "Ready to review", ORANGE),
            ]
        ):
            self.stat_card(stat_row, *item).pack(side="left", fill="both", expand=True, padx=(0 if index == 0 else 12, 0))

        chart_row = tk.Frame(self.content, bg=BG)
        chart_row.pack(fill="x", padx=34, pady=(20, 16))
        activity_panel = self.panel(chart_row, 16)
        activity_panel.pack(side="left", fill="both", expand=True)
        retention_panel = self.panel(chart_row, 16)
        retention_panel.pack(side="left", fill="both", expand=True, padx=(14, 0))
        self.make_label(activity_panel, "Daily reviews", 11, TEXT, "bold", bg=PANEL).pack(anchor="w")
        self.make_label(activity_panel, "Cards reviewed · last 14 days", 8, MUTED, bg=PANEL).pack(anchor="w", pady=(3, 8))
        activity_canvas = tk.Canvas(activity_panel, height=190, bg=PANEL, highlightthickness=0)
        activity_canvas.pack(fill="both", expand=True)
        self.make_label(retention_panel, "Recall rate", 11, TEXT, "bold", bg=PANEL).pack(anchor="w")
        self.make_label(retention_panel, "Successful ratings · last 14 days", 8, MUTED, bg=PANEL).pack(anchor="w", pady=(3, 8))
        retention_canvas = tk.Canvas(retention_panel, height=190, bg=PANEL, highlightthickness=0)
        retention_canvas.pack(fill="both", expand=True)
        activity = self.database.get_daily_activity(14, deck_id)
        self.draw_bar_chart(activity_canvas, activity)
        self.draw_retention_chart(retention_canvas, activity)

        history_panel = self.panel(self.content, 14)
        history_panel.pack(fill="both", expand=True, padx=34, pady=(0, 24))
        self.make_label(history_panel, "Study history", 11, TEXT, "bold", bg=PANEL).pack(anchor="w", padx=4, pady=(0, 10))
        columns = ("date", "deck", "cards", "correct", "again", "duration")
        tree = ttk.Treeview(history_panel, columns=columns, show="headings", height=7)
        for column, label, width in [
            ("date", "DATE", 180),
            ("deck", "DECK", 260),
            ("cards", "CARDS REVIEWED", 140),
            ("correct", "SUCCESSFUL", 120),
            ("again", "AGAIN", 100),
            ("duration", "DURATION", 120),
        ]:
            tree.heading(column, text=label)
            tree.column(column, width=width, anchor="w" if column in ("date", "deck") else "center")
        tree.pack(fill="both", expand=True, padx=4, pady=(0, 4))
        for session in self.database.get_history(30, deck_id):
            stamp = session["started_at"][:16].replace("T", "  ")
            tree.insert(
                "",
                "end",
                values=(
                    stamp,
                    session["deck_name"],
                    session["cards_reviewed"],
                    session["correct_count"],
                    session["again_count"],
                    self.format_duration(session["duration_seconds"]),
                ),
            )

    def refresh_progress_page(self):
        self.show_page("progress")

    def draw_bar_chart(self, canvas, activity):
        canvas.delete("all")
        canvas.update_idletasks()
        width = max(360, canvas.winfo_width())
        height = max(170, canvas.winfo_height())
        left, right, top, bottom = 28, width - 12, 12, height - 28
        max_value = max([item["reviews"] for item in activity] + [1])
        plot_height = bottom - top
        canvas.create_line(left, bottom, right, bottom, fill=BORDER)
        for step in range(1, 4):
            y = bottom - plot_height * step / 4
            canvas.create_line(left, y, right, y, fill="#1B2B42", dash=(2, 4))
        slot = (right - left) / max(1, len(activity))
        bar_width = max(5, slot * 0.48)
        for index, item in enumerate(activity):
            x = left + index * slot + (slot - bar_width) / 2
            bar_height = plot_height * item["reviews"] / max_value
            color = BLUE if item["reviews"] else "#26364C"
            canvas.create_rectangle(x, bottom - bar_height, x + bar_width, bottom, fill=color, width=0)
            if index % 2 == 0 or index == len(activity) - 1:
                canvas.create_text(x + bar_width / 2, bottom + 13, text=item["day"].strftime("%d"), fill=MUTED, font=("Segoe UI", 7))

    def draw_retention_chart(self, canvas, activity):
        canvas.delete("all")
        canvas.update_idletasks()
        width = max(360, canvas.winfo_width())
        height = max(170, canvas.winfo_height())
        left, right, top, bottom = 28, width - 14, 14, height - 28
        plot_height = bottom - top
        for step in range(0, 5):
            value = step * 25
            y = bottom - plot_height * value / 100
            canvas.create_line(left, y, right, y, fill="#1B2B42", dash=(2, 4))
            canvas.create_text(13, y, text=str(value), fill=MUTED, font=("Segoe UI", 7))
        points = []
        slot = (right - left) / max(1, len(activity) - 1)
        for index, item in enumerate(activity):
            x = left + index * slot
            y = bottom - plot_height * item["retention"] / 100
            points.extend([x, y])
            if index % 2 == 0 or index == len(activity) - 1:
                canvas.create_text(x, bottom + 13, text=item["day"].strftime("%d"), fill=MUTED, font=("Segoe UI", 7))
        if len(points) >= 4:
            canvas.create_line(*points, fill=CYAN, width=2, smooth=True)
            for index in range(0, len(points), 2):
                canvas.create_oval(points[index] - 3, points[index + 1] - 3, points[index] + 3, points[index + 1] + 3, fill=CYAN, outline=PANEL)

    def close_app(self):
        if self.active_session_id is not None:
            self.database.finish_session(self.active_session_id, self.session_started_at)
        self.database.close()
        self.destroy()


def run():
    app = RecallDeckApp()
    app.mainloop()
