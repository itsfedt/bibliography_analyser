"""Bibliographic Database Analysis desktop application."""

from __future__ import annotations

from pathlib import Path
from tkinter import Menu, RIGHT, Scrollbar, filedialog, messagebox, ttk
import tkinter as tk

import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from tktooltip import ToolTip

from analysis import Information
from data_io import load_dataframe
from export_reports import export_pdf, export_xlsx
from network import (
    build_coauthor_graph,
    collaboration_stats,
    export_edges_csv,
    export_network_png,
    filter_graph,
    overview_metrics,
    plot_coauthor_network,
    plot_ranking_bars,
    stats_as_rows,
    top_edges,
    top_frequency_table,
)
from pages import (
    AVERAGES_PER_TYPE,
    COAUTHOR_NETWORK,
    COLLABORATION_STATS,
    KEYWORDS_AND_AUTHORS,
    OVERVIEW,
    PAGE_BY_ID,
    PAGES,
    PUBLICATION_PER_SOURCE,
    PUBLICATION_PER_TYPE,
    PUBLICATION_PER_YEAR,
    PUBLICATION_WITH_DOI,
    TOP_AUTHORS_KEYWORDS,
)

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("green")

APP_WIDTH, APP_HEIGHT = 1280, 820
PRODUCT_NAME = "Publication Analyser"
ROOT = Path(__file__).resolve().parent
EXAMPLE_PATHS = (
    ROOT / "tests" / "examplesheet.csv",
    ROOT / "tests" / "examplesheet.xlsx",
)
SIDEBAR_WIDTH = 210


class App(ctk.CTk):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.title(PRODUCT_NAME)
        self.geometry(f"{APP_WIDTH}x{APP_HEIGHT}")
        self.minsize(1100, 700)

        icon_path = ROOT / "image" / "colapsLogo.ico"
        if icon_path.exists():
            self.iconbitmap(str(icon_path))

        self.mode = "dark"
        self.primary_color = "#413F42"
        self.secondary_color = "#2b2b2b"
        self.accent_color = "#2FA572"
        self.page = OVERVIEW
        self.rowcount = 0
        self.full_info = Information()
        self.Info = Information()
        self.order = True
        self.chart_canvas = None
        self.has_data = False
        self.coauthor_graph = None
        self.year_from = None
        self.year_to = None
        self.network_top_n = 10
        self.network_min_weight = 1
        self.show_network_labels = True
        self.nav_buttons: dict[str, ctk.CTkButton] = {}

        self._build_style()
        self._build_shell()
        self._build_menus()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.show_welcome()

    # ------------------------------------------------------------------ shell
    def _build_style(self):
        self.style = ttk.Style()
        self.style.theme_use("clam")
        self.style.configure(
            "Treeview",
            background=self.primary_color,
            foreground="white",
            rowheight=36,
            fieldbackground=self.primary_color,
            borderwidth=0,
        )
        self.style.configure(
            "Treeview.Heading",
            background=self.secondary_color,
            foreground="white",
            relief="flat",
        )
        self.style.map("Treeview", background=[["selected", self.accent_color]])

    def _build_shell(self):
        self.top_bar = ctk.CTkFrame(self, height=56, corner_radius=0)
        self.top_bar.pack(fill="x", side="top")
        self.top_bar.pack_propagate(False)

        self.brand_label = ctk.CTkLabel(
            self.top_bar,
            text=PRODUCT_NAME,
            font=ctk.CTkFont(size=18, weight="bold"),
        )
        self.brand_label.pack(side="left", padx=16, pady=10)

        self.upload_button = ctk.CTkButton(
            self.top_bar, text="Upload file", width=120, command=self.upload_file
        )
        self.upload_button.pack(side="left", padx=6, pady=10)
        ToolTip(
            self.upload_button,
            msg="Upload an .xlsx, .csv, or .ods bibliographic table",
            delay=0.3,
            follow=True,
            parent_kwargs={"bg": "#1a1a1a", "padx": 4, "pady": 4},
            fg="white",
            bg=self.accent_color,
            padx=8,
            pady=6,
        )

        self.theme_button = ctk.CTkButton(
            self.top_bar, text="Light mode", width=100, command=self.change_mode
        )
        self.theme_button.pack(side="right", padx=16, pady=10)

        self.export_menu_button = ctk.CTkButton(
            self.top_bar, text="Export", width=90, command=self.open_export_menu
        )
        self.about_button = ctk.CTkButton(
            self.top_bar, text="About", width=80, command=self.show_about
        )
        self.about_button.pack(side="right", padx=6, pady=10)

        self.body = ctk.CTkFrame(self, fg_color="transparent")
        self.body.pack(fill="both", expand=True, padx=10, pady=8)

        # Outer frame owns the fixed width; scrollable inner frame must NOT use
        # pack_propagate(False) or CustomTkinter hides its children.
        self.sidebar_container = ctk.CTkFrame(self.body, width=SIDEBAR_WIDTH)
        self.sidebar_container.pack(side="left", fill="y", padx=(0, 8))
        self.sidebar_container.pack_propagate(False)

        ctk.CTkLabel(
            self.sidebar_container,
            text="Analyses",
            font=ctk.CTkFont(size=14, weight="bold"),
            anchor="w",
        ).pack(fill="x", padx=12, pady=(12, 6))

        self.sidebar = ctk.CTkScrollableFrame(
            self.sidebar_container,
            fg_color="transparent",
            width=SIDEBAR_WIDTH - 16,
        )
        self.sidebar.pack(fill="both", expand=True, padx=6, pady=(0, 8))

        for page in PAGES:
            btn = ctk.CTkButton(
                self.sidebar,
                text=page.menu_label,
                anchor="w",
                height=32,
                fg_color="transparent",
                text_color=("gray20", "gray85"),
                hover_color=("gray75", "gray35"),
                command=lambda page_id=page.id: self.open_page(page_id),
            )
            btn.pack(fill="x", pady=2, padx=2)
            self.nav_buttons[page.id] = btn

        self.main_pane = ctk.CTkFrame(self.body)
        self.main_pane.pack(side="left", fill="both", expand=True)

        self.context_bar = ctk.CTkFrame(self.main_pane)
        self._build_filter_controls(self.context_bar)

        self.network_bar = ctk.CTkFrame(self.main_pane)
        self._build_network_controls(self.network_bar)

        self.page_title = ctk.CTkLabel(
            self.main_pane,
            text="",
            font=ctk.CTkFont(size=16, weight="bold"),
            anchor="w",
        )
        self.page_subtitle = ctk.CTkLabel(
            self.main_pane,
            text="",
            anchor="w",
            justify="left",
            wraplength=900,
        )

        self.stage = ctk.CTkFrame(self.main_pane, fg_color="transparent")
        self.stage.pack(fill="both", expand=True, padx=8, pady=8)

        self.status_bar = ctk.CTkLabel(
            self.main_pane, text="Upload a bibliographic file to begin.", anchor="w"
        )
        self.status_bar.pack(fill="x", padx=12, pady=(0, 8))

        # Reusable content hosts inside stage
        self.welcome_frame = ctk.CTkFrame(self.stage)
        self.kpi_frame = ctk.CTkScrollableFrame(self.stage)
        self.split_frame = ctk.CTkFrame(self.stage, fg_color="transparent")
        self.table_host = ctk.CTkFrame(self.split_frame, fg_color="transparent")
        self.chart_host = ctk.CTkFrame(self.split_frame, fg_color="transparent")

        self.display_scroll = Scrollbar(self.table_host)
        self.display_text = ttk.Treeview(
            self.table_host,
            selectmode="browse",
            yscrollcommand=self.display_scroll.set,
        )
        self.display_scroll.config(command=self.display_text.yview)
        self.display_text.tag_configure("oddrow", background=self.secondary_color)
        self.display_text.tag_configure("evenrow", background=self.primary_color)

        self._set_analysis_chrome(False)

    def _build_filter_controls(self, parent):
        ctk.CTkLabel(parent, text="Year from").pack(side="left", padx=(12, 4), pady=8)
        self.year_from_entry = ctk.CTkEntry(parent, width=80)
        self.year_from_entry.pack(side="left", padx=4, pady=8)

        ctk.CTkLabel(parent, text="Year to").pack(side="left", padx=(12, 4), pady=8)
        self.year_to_entry = ctk.CTkEntry(parent, width=80)
        self.year_to_entry.pack(side="left", padx=4, pady=8)

        self.apply_filter_button = ctk.CTkButton(
            parent, text="Apply filter", width=110, command=self.apply_year_filter
        )
        self.apply_filter_button.pack(side="left", padx=6, pady=8)
        self.clear_filter_button = ctk.CTkButton(
            parent,
            text="Clear",
            width=70,
            fg_color="transparent",
            border_width=1,
            command=self.clear_year_filter,
        )
        self.clear_filter_button.pack(side="left", padx=4, pady=8)
        self.filter_status = ctk.CTkLabel(parent, text="Showing all years", anchor="w")
        self.filter_status.pack(side="left", padx=12, pady=8)

    def _build_network_controls(self, parent):
        ctk.CTkLabel(parent, text="Top N authors").pack(side="left", padx=(12, 4), pady=8)
        self.top_n_entry = ctk.CTkEntry(parent, width=70)
        self.top_n_entry.insert(0, "10")
        self.top_n_entry.pack(side="left", padx=4, pady=8)

        ctk.CTkLabel(parent, text="Min edge weight").pack(side="left", padx=(12, 4), pady=8)
        self.min_weight_entry = ctk.CTkEntry(parent, width=70)
        self.min_weight_entry.insert(0, "1")
        self.min_weight_entry.pack(side="left", padx=4, pady=8)

        self.show_labels_check = ctk.CTkCheckBox(parent, text="Show labels")
        self.show_labels_check.select()
        self.show_labels_check.pack(side="left", padx=10, pady=8)

        self.apply_network_button = ctk.CTkButton(
            parent, text="Update graph", width=120, command=self.apply_network_settings
        )
        self.apply_network_button.pack(side="left", padx=6, pady=8)

    def _build_menus(self):
        menubar = Menu(self)
        file_menu = Menu(menubar, tearoff=0)
        file_menu.add_command(label="Upload File", command=self.upload_file)
        file_menu.add_separator()
        file_menu.add_command(label="Export PDF", command=self.export_pdf)
        file_menu.add_command(label="Export Excel", command=self.export_xlsx)
        file_menu.add_command(label="Export co-author edges CSV", command=self.export_edges)
        file_menu.add_command(label="Export network PNG", command=self.export_network_image)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self._on_close)
        menubar.add_cascade(label="File", menu=file_menu)

        view_menu = Menu(menubar, tearoff=0)
        view_menu.add_command(label="Switch light/dark mode", command=self.change_mode)
        menubar.add_cascade(label="View", menu=view_menu)

        task_menu = Menu(menubar, tearoff=0)
        for page in PAGES:
            task_menu.add_command(
                label=page.menu_label,
                command=lambda page_id=page.id: self.open_page(page_id),
            )
        menubar.add_cascade(label="Analyse", menu=task_menu)

        help_menu = Menu(menubar, tearoff=0)
        help_menu.add_command(label="About", command=self.show_about)
        menubar.add_cascade(label="Help", menu=help_menu)
        self.config(menu=menubar)
        self._export_menu = file_menu

    # ----------------------------------------------------------- chrome state
    def _set_analysis_chrome(self, enabled: bool):
        if enabled:
            self.context_bar.pack(fill="x", padx=8, pady=(8, 0))
            self.export_menu_button.pack(side="right", padx=6, pady=10, before=self.about_button)
            self.page_title.pack(fill="x", padx=12, pady=(10, 0))
            self.page_subtitle.pack(fill="x", padx=12, pady=(2, 0))
        else:
            self.context_bar.pack_forget()
            self.network_bar.pack_forget()
            self.export_menu_button.pack_forget()
            self.page_title.pack_forget()
            self.page_subtitle.pack_forget()

        for btn in self.nav_buttons.values():
            # Keep labels readable when disabled (transparent+disabled looked empty).
            btn.configure(state="normal" if enabled else "disabled")
        if not enabled:
            self._highlight_nav("")

    def _set_network_bar(self, visible: bool):
        if visible:
            self.network_bar.pack(fill="x", padx=8, pady=(6, 0), after=self.context_bar)
        else:
            self.network_bar.pack_forget()

    def _highlight_nav(self, page_id: str):
        for pid, btn in self.nav_buttons.items():
            if pid == page_id:
                btn.configure(fg_color=self.accent_color, text_color="white")
            else:
                btn.configure(
                    fg_color="transparent",
                    text_color=("gray25", "gray80"),
                )

    def _on_close(self):
        """Clean up matplotlib canvases before destroying Tk (avoids exit errors)."""
        try:
            import matplotlib.pyplot as plt

            if self.chart_canvas is not None:
                try:
                    self.chart_canvas.get_tk_widget().destroy()
                except tk.TclError:
                    pass
                self.chart_canvas = None
            plt.close("all")
        finally:
            self.destroy()

    def _set_status(self, message: str):
        self.status_bar.configure(text=message)

    def open_export_menu(self):
        # Present the same choices as the File export section via a small menu.
        menu = Menu(self, tearoff=0)
        menu.add_command(label="PDF report", command=self.export_pdf)
        menu.add_command(label="Excel workbook", command=self.export_xlsx)
        menu.add_command(label="Co-author edges CSV", command=self.export_edges)
        menu.add_command(label="Network PNG", command=self.export_network_image)
        try:
            menu.tk_popup(self.export_menu_button.winfo_rootx(), self.export_menu_button.winfo_rooty() + 36)
        finally:
            menu.grab_release()

    # ----------------------------------------------------------- stage helpers
    def _clear_stage(self):
        if self.chart_canvas is not None:
            try:
                self.chart_canvas.get_tk_widget().destroy()
            except tk.TclError:
                pass
            self.chart_canvas = None
        self._clear_tree()
        for child in self.kpi_frame.winfo_children():
            child.destroy()
        for child in self.welcome_frame.winfo_children():
            child.destroy()
        self.welcome_frame.pack_forget()
        self.kpi_frame.pack_forget()
        self.split_frame.pack_forget()
        try:
            self.table_host.grid_forget()
            self.chart_host.grid_forget()
        except tk.TclError:
            pass
        self.table_host.pack_forget()
        self.chart_host.pack_forget()
        self.display_scroll.pack_forget()
        self.display_text.pack_forget()

    def _clear_tree(self):
        self.display_text.delete(*self.display_text.get_children())
        self.rowcount = 0

    def _insert_rows(self, rows):
        for row in rows:
            tag = "evenrow" if self.rowcount % 2 == 0 else "oddrow"
            self.display_text.insert("", "end", values=row, tags=(tag,))
            self.rowcount += 1

    def _configure_columns(self, columns, widths=None, sort_page=None):
        widths = widths or {}
        self.display_text["columns"] = list(columns)
        self.display_text["show"] = "headings"
        for col in columns:
            self.display_text.column(col, anchor=tk.CENTER, width=widths.get(col, 150))
            if sort_page:
                self.display_text.heading(
                    col,
                    text=col,
                    command=lambda c=col: self.show_page(
                        which=sort_page, order=not self.order, clmn=c
                    ),
                )
            else:
                self.display_text.heading(col, text=col)

    def clear_chart(self):
        if self.chart_canvas is not None:
            self.chart_canvas.get_tk_widget().destroy()
            self.chart_canvas = None
        for child in self.chart_host.winfo_children():
            child.destroy()

    def _embed_figure(self, fig, master=None):
        host = master or self.chart_host
        if master is None:
            self.clear_chart()
        else:
            for child in host.winfo_children():
                child.destroy()
        self.chart_canvas = FigureCanvasTkAgg(fig, master=host)
        self.chart_canvas.draw()
        self.chart_canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True, padx=4, pady=4)

    def _show_table_only(self):
        self.split_frame.pack(fill="both", expand=True)
        try:
            self.table_host.grid_forget()
            self.chart_host.grid_forget()
        except tk.TclError:
            pass
        self.table_host.pack(fill="both", expand=True)
        self.display_scroll.pack(side=RIGHT, fill="y")
        self.display_text.pack(fill=tk.BOTH, expand=True, padx=(0, 4))

    def _show_split(self, table_side="left"):
        self.split_frame.pack(fill="both", expand=True)
        self.split_frame.grid_columnconfigure(0, weight=1 if table_side == "left" else 2)
        self.split_frame.grid_columnconfigure(1, weight=2 if table_side == "left" else 1)
        self.split_frame.grid_rowconfigure(0, weight=1)
        self.table_host.pack_forget()
        self.chart_host.pack_forget()
        if table_side == "left":
            self.table_host.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
            self.chart_host.grid(row=0, column=1, sticky="nsew")
        else:
            self.chart_host.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
            self.table_host.grid(row=0, column=1, sticky="nsew")
        self.display_scroll.pack(side=RIGHT, fill="y")
        self.display_text.pack(fill=tk.BOTH, expand=True)

    def _show_kpi_cards(self, metrics: list[tuple[str, str]], columns: int = 3):
        self.kpi_frame.pack(fill="both", expand=True, padx=4, pady=4)
        for index, (label, value) in enumerate(metrics):
            card = ctk.CTkFrame(self.kpi_frame)
            card.grid(row=index // columns, column=index % columns, padx=8, pady=8, sticky="nsew")
            ctk.CTkLabel(
                card,
                text=str(value),
                font=ctk.CTkFont(size=22, weight="bold"),
            ).pack(padx=16, pady=(16, 4))
            ctk.CTkLabel(card, text=label, text_color=("gray30", "gray70")).pack(
                padx=16, pady=(0, 16)
            )
        for col in range(columns):
            self.kpi_frame.grid_columnconfigure(col, weight=1)

    # ----------------------------------------------------------- welcome / nav
    def show_welcome(self):
        self.has_data = False
        self._set_analysis_chrome(False)
        self._highlight_nav("")
        self._clear_stage()
        self.welcome_frame.pack(fill="both", expand=True, padx=20, pady=20)

        ctk.CTkLabel(
            self.welcome_frame,
            text=PRODUCT_NAME,
            font=ctk.CTkFont(size=28, weight="bold"),
        ).pack(pady=(40, 8))
        ctk.CTkLabel(
            self.welcome_frame,
            text=(
                "Explore bibliographic datasets: counts, trends, rankings, "
                "and co-author networks."
            ),
            wraplength=640,
            justify="center",
        ).pack(pady=4)
        ctk.CTkButton(
            self.welcome_frame,
            text="Upload bibliographic file",
            width=220,
            height=40,
            command=self.upload_file,
        ).pack(pady=20)

        format_box = ctk.CTkFrame(self.welcome_frame)
        format_box.pack(pady=10, padx=40, fill="x")
        ctk.CTkLabel(
            format_box,
            text="Expected file format",
            font=ctk.CTkFont(weight="bold"),
        ).pack(anchor="w", padx=16, pady=(12, 4))
        ctk.CTkLabel(
            format_box,
            text=(
                "Accepted: .xlsx, .csv, .ods\n"
                "Required columns (aliases supported): Publication Type, Authors, "
                "Article Title, Source Title, Author Keywords, Keywords Plus, "
                "Document Type, Publication Year, ISSN, DOI, Number of Pages, Source."
            ),
            justify="left",
            wraplength=700,
            anchor="w",
        ).pack(anchor="w", padx=16, pady=(0, 12))

        if any(path.exists() for path in EXAMPLE_PATHS):
            ctk.CTkLabel(
                self.welcome_frame,
                text="A sample table is available under tests/ for format reference.",
                text_color=("gray40", "gray60"),
            ).pack(pady=8)

        self._set_status("Upload a bibliographic file to begin.")

    def open_page(self, page_id: str):
        if not self.has_data:
            messagebox.showinfo(
                "Upload required",
                "Please upload a bibliographic file before opening analyses.",
            )
            return
        self.page = page_id
        self.render_page()

    def render_page(self, order: bool = True, clmn=None):
        if not self.has_data:
            self.show_welcome()
            return
        self.order = order
        page = PAGE_BY_ID[self.page]
        self._set_analysis_chrome(True)
        self._highlight_nav(self.page)
        self.page_title.configure(text=page.menu_label)
        self.page_subtitle.configure(text=page.description)
        self._set_network_bar(self.page == COAUTHOR_NETWORK)
        self.show_page(which=self.page, order=order, clmn=clmn)

    # ----------------------------------------------------------- page content
    def show_page(self, which, order=True, clmn=None):
        self.order = order
        self._clear_stage()

        if which == OVERVIEW:
            if self.coauthor_graph is None:
                self.coauthor_graph = build_coauthor_graph(self.Info)
            metrics = overview_metrics(self.Info, self.coauthor_graph)
            self._show_kpi_cards(metrics, columns=3)
            if self.Info.get_publication_years():
                chart_wrap = ctk.CTkFrame(self.kpi_frame)
                chart_wrap.grid(row=4, column=0, columnspan=3, sticky="nsew", padx=8, pady=12)
                self._embed_figure(self.Info.plot_histogram(), master=chart_wrap)
            self._set_status("Overview ready. Choose an analysis in the sidebar.")

        elif which == KEYWORDS_AND_AUTHORS:
            info = self.Info.get_printable_info()
            if clmn is not None and clmn in info.columns:
                info = info.sort_values(by=[clmn], ascending=order)
            self._configure_columns(
                info.columns,
                widths={
                    "Article Title": 420,
                    "Source Title": 220,
                    "Number of Keywords": 130,
                    "Number of Authors": 130,
                },
                sort_page=which,
            )
            self._insert_rows(info.to_numpy().tolist())
            self._show_table_only()
            self._set_status(f"{len(info)} publications listed. Click column headers to sort.")

        elif which == PUBLICATION_PER_TYPE:
            info = self.Info.get_publication_types()
            self._configure_columns(
                ("Publication Type", "Count"),
                widths={"Publication Type": 260, "Count": 120},
            )
            self._insert_rows(list(info.items()))
            self._show_split(table_side="left")
            self._embed_figure(
                plot_ranking_bars(
                    {str(k): int(v) for k, v in info.items()},
                    limit=15,
                    title="Publications by type",
                )
            )
            self._set_status(f"{len(info)} publication types.")

        elif which == AVERAGES_PER_TYPE:
            info = self.Info.averages()
            self._configure_columns(info.columns, widths={col: 150 for col in info.columns})
            self._insert_rows(info.to_numpy().tolist())
            self._show_table_only()
            self._set_status("Averages shown as mean (std).")

        elif which == PUBLICATION_PER_SOURCE:
            info = self.Info.get_source_title()
            self._configure_columns(
                ("Source Title", "Count"),
                widths={"Source Title": 360, "Count": 100},
            )
            self._insert_rows(list(info.items()))
            self._show_split(table_side="left")
            self._embed_figure(
                plot_ranking_bars(
                    {str(k): int(v) for k, v in info.items()},
                    limit=12,
                    title="Top sources",
                )
            )
            self._set_status(f"{len(info)} source titles.")

        elif which == PUBLICATION_WITH_DOI:
            total, with_doi = self.Info.doi_summary()
            pct = f"{(100.0 * with_doi / total):.1f}%" if total else "n/a"
            self._show_kpi_cards(
                [
                    ("Publications", str(total)),
                    ("With DOI", str(with_doi)),
                    ("DOI coverage", pct),
                    ("Missing DOI", str(max(total - with_doi, 0))),
                ],
                columns=4,
            )
            self._set_status("DOI values marked n/a / empty are treated as missing.")

        elif which == PUBLICATION_PER_YEAR:
            info = self.Info.get_publication_years()
            self._configure_columns(
                ("Publication Year", "Count"),
                widths={"Publication Year": 180, "Count": 120},
            )
            self._insert_rows(list(info.items()))
            self._show_split(table_side="left")
            if info:
                self._embed_figure(self.Info.plot_histogram())
            self._set_status(f"{len(info)} year buckets.")

        elif which == TOP_AUTHORS_KEYWORDS:
            authors = top_frequency_table(self.Info.get_authors(), limit=20, label="Author")
            keywords = top_frequency_table(self.Info.get_keywords(), limit=20, label="Keyword")
            rows = [["Author", name, count] for name, count in authors.to_numpy().tolist()]
            rows.extend(
                [["Keyword", name, count] for name, count in keywords.to_numpy().tolist()]
            )
            self._configure_columns(
                ("Category", "Name", "Count"),
                widths={"Category": 100, "Name": 280, "Count": 90},
            )
            self._insert_rows(rows)
            self._show_split(table_side="left")
            self._embed_figure(
                plot_ranking_bars(
                    self.Info.get_authors(),
                    limit=12,
                    title="Top authors",
                    xlabel="Publications",
                )
            )
            self._set_status("Table lists top authors and keywords; chart shows top authors.")

        elif which == COAUTHOR_NETWORK:
            if self.coauthor_graph is None:
                self.coauthor_graph = build_coauthor_graph(self.Info)
            full_nodes = self.coauthor_graph.number_of_nodes()
            drawable = filter_graph(
                self.coauthor_graph,
                top_n_nodes=self.network_top_n,
                min_edge_weight=self.network_min_weight,
                hide_isolates=True,
            )
            edges = top_edges(self.coauthor_graph, limit=40)
            self._configure_columns(
                ("Author A", "Author B", "Together"),
                widths={"Author A": 150, "Author B": 150, "Together": 80},
            )
            if edges.empty:
                self._insert_rows([["(none)", "(none)", 0]])
            else:
                self._insert_rows(edges.to_numpy().tolist())

            title = "Co-author network"
            if full_nodes > self.network_top_n:
                title = (
                    f"Top {self.network_top_n} of {full_nodes} authors "
                    f"(min weight {self.network_min_weight})"
                )
            # Graph dominant: chart left/large, edges right
            self._show_split(table_side="right")
            self._embed_figure(
                plot_coauthor_network(
                    drawable,
                    show_labels=self.show_network_labels,
                    title=title,
                )
            )
            self._set_status(
                f"Graph shows {drawable.number_of_nodes()} nodes / "
                f"{drawable.number_of_edges()} edges. Export from the Export menu."
            )

        elif which == COLLABORATION_STATS:
            if self.coauthor_graph is None:
                self.coauthor_graph = build_coauthor_graph(self.Info)
            stats = collaboration_stats(self.Info, self.coauthor_graph)
            self._show_kpi_cards(
                [(label, str(value)) for label, value in stats_as_rows(stats)],
                columns=3,
            )
            self._set_status("Collaboration metrics for the active year filter.")

    # ----------------------------------------------------------- data actions
    def _parse_optional_int(self, value: str, field_name: str) -> int | None:
        text = value.strip()
        if not text:
            return None
        try:
            return int(text)
        except ValueError as exc:
            raise ValueError(f"{field_name} must be an integer.") from exc

    def apply_year_filter(self):
        if not self.has_data:
            return
        try:
            year_from = self._parse_optional_int(self.year_from_entry.get(), "Year from")
            year_to = self._parse_optional_int(self.year_to_entry.get(), "Year to")
        except ValueError as exc:
            messagebox.showwarning("Invalid year", str(exc))
            return
        if year_from is not None and year_to is not None and year_from > year_to:
            messagebox.showwarning("Invalid range", "Year from cannot be after Year to.")
            return
        self.year_from = year_from
        self.year_to = year_to
        self._refresh_active_info()
        self.render_page()

    def clear_year_filter(self):
        self.year_from = None
        self.year_to = None
        self.year_from_entry.delete(0, tk.END)
        self.year_to_entry.delete(0, tk.END)
        if self.has_data:
            ymin, ymax = self.full_info.year_bounds()
            if ymin is not None:
                self.year_from_entry.insert(0, str(ymin))
                self.year_to_entry.insert(0, str(ymax))
            self._refresh_active_info()
            self.render_page()

    def _refresh_active_info(self):
        if self.year_from is None and self.year_to is None:
            self.Info = self.full_info
            count = len(self.Info.get_info())
            self.filter_status.configure(text=f"Showing all years ({count} publications)")
        else:
            self.Info = self.full_info.filter_by_year(self.year_from, self.year_to)
            left = self.year_from if self.year_from is not None else "…"
            right = self.year_to if self.year_to is not None else "…"
            count = len(self.Info.get_info())
            self.filter_status.configure(text=f"{left}–{right} · {count} publications")
        self.coauthor_graph = build_coauthor_graph(self.Info)

    def apply_network_settings(self):
        if not self.has_data:
            return
        try:
            top_n = self._parse_optional_int(self.top_n_entry.get(), "Top N") or 10
            min_weight = self._parse_optional_int(self.min_weight_entry.get(), "Min weight") or 1
        except ValueError as exc:
            messagebox.showwarning("Invalid setting", str(exc))
            return
        if top_n < 1 or min_weight < 1:
            messagebox.showwarning("Invalid setting", "Top N and min weight must be >= 1.")
            return
        self.network_top_n = top_n
        self.network_min_weight = min_weight
        self.show_network_labels = bool(self.show_labels_check.get())
        if self.page == COAUTHOR_NETWORK:
            self.render_page()

    def upload_file(self):
        file_path = filedialog.askopenfilename(
            filetypes=[
                ("Excel files", "*.xlsx"),
                ("CSV files", "*.csv"),
                ("OpenDocument Spreadsheet", "*.ods"),
            ]
        )
        if not file_path:
            return
        try:
            df = load_dataframe(file_path)
            self.full_info = Information()
            self.full_info.upload_info(df)
            self.has_data = True
            ymin, ymax = self.full_info.year_bounds()
            self.year_from_entry.delete(0, tk.END)
            self.year_to_entry.delete(0, tk.END)
            if ymin is not None:
                self.year_from_entry.insert(0, str(ymin))
                self.year_to_entry.insert(0, str(ymax))
            self.year_from = None
            self.year_to = None
            self._refresh_active_info()
            self.page = OVERVIEW
            self.render_page()
            self._set_status(
                f"Loaded {len(self.full_info.get_info())} publications from {Path(file_path).name}."
            )
        except Exception as exc:
            messagebox.showwarning("Could not load file", str(exc))

    def change_mode(self):
        if self.mode == "dark":
            ctk.set_appearance_mode("light")
            self.mode = "light"
            self.primary_color = "white"
            self.secondary_color = "#dbdbdb"
            foreground = "black"
            self.theme_button.configure(text="Dark mode")
        else:
            ctk.set_appearance_mode("dark")
            self.mode = "dark"
            self.primary_color = "#413F42"
            self.secondary_color = "#2b2b2b"
            foreground = "white"
            self.theme_button.configure(text="Light mode")

        self.display_text.tag_configure("oddrow", background=self.primary_color)
        self.display_text.tag_configure("evenrow", background=self.secondary_color)
        self.style.configure(
            "Treeview",
            background=self.primary_color,
            foreground=foreground,
            fieldbackground=self.primary_color,
        )
        self.style.configure(
            "Treeview.Heading",
            background=self.secondary_color,
            foreground=foreground,
        )
        if self.has_data:
            self._highlight_nav(self.page)

    def show_about(self):
        messagebox.showinfo(
            "About",
            f"{PRODUCT_NAME}\n\n"
            "Explore bibliographic databases (xlsx / csv / ods):\n"
            "summaries, rankings, year trends, and co-author networks.",
        )

    # -------------------------------------------------------------- exports
    def export_pdf(self):
        if not self.has_data:
            messagebox.showinfo("No data", "Upload a bibliographic file first.")
            return
        file_path = filedialog.asksaveasfilename(defaultextension=".pdf")
        if file_path:
            export_pdf(self.Info, file_path)
            self._set_status(f"Saved PDF: {Path(file_path).name}")

    def export_xlsx(self):
        if not self.has_data:
            messagebox.showinfo("No data", "Upload a bibliographic file first.")
            return
        file_path = filedialog.asksaveasfilename(
            defaultextension=".xlsx", filetypes=[("Excel files", "*.xlsx")]
        )
        if file_path:
            export_xlsx(self.Info, file_path)
            self._set_status(f"Saved Excel: {Path(file_path).name}")

    def export_edges(self):
        if not self.has_data:
            messagebox.showinfo("No data", "Upload a bibliographic file first.")
            return
        if self.coauthor_graph is None:
            self.coauthor_graph = build_coauthor_graph(self.Info)
        file_path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")],
        )
        if file_path:
            export_edges_csv(self.coauthor_graph, file_path)
            self._set_status(f"Saved edges CSV: {Path(file_path).name}")

    def export_network_image(self):
        if not self.has_data:
            messagebox.showinfo("No data", "Upload a bibliographic file first.")
            return
        if self.coauthor_graph is None:
            self.coauthor_graph = build_coauthor_graph(self.Info)
        drawable = filter_graph(
            self.coauthor_graph,
            top_n_nodes=self.network_top_n,
            min_edge_weight=self.network_min_weight,
            hide_isolates=True,
        )
        file_path = filedialog.asksaveasfilename(
            defaultextension=".png",
            filetypes=[("PNG images", "*.png")],
        )
        if file_path:
            export_network_png(
                drawable,
                file_path,
                show_labels=self.show_network_labels,
            )
            self._set_status(f"Saved network PNG: {Path(file_path).name}")


if __name__ == "__main__":
    app = App()
    app.mainloop()
