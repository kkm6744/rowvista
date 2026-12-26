"""Optional file picker. Tk owns the UI and a single worker owns the comparison."""

from __future__ import annotations

import csv
import locale
import sqlite3
import tkinter as tk
import webbrowser
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tkinter import filedialog, ttk

from rowvista.files import Problem, read_header
from rowvista.policy import Policy
from rowvista.review import Files, review

INK, MUTED, ACCENT, BG = "#192338", "#57657c", "#4353da", "#f4f6fb"
FILE_ERRORS = (OSError, ValueError, csv.Error, EOFError, zlib.error, sqlite3.Error)


class Desktop:
    def __init__(self, root: tk.Tk, language: str):
        self.root = root
        self.zh = language == "zh"
        self.paths: list[Path | None] = [None, None]
        self.headers = [[], []]
        self.busy = False
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.result = None
        self.samples = tk.BooleanVar(root, value=False)
        self.status = tk.StringVar(root)
        self.selectors = []
        self.file_buttons = []
        root.title("RowVista")
        root.configure(bg=BG)
        root.minsize(660, 510)
        root.geometry("790x570")
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.build()
        self.refresh()

    def t(self, en, zh):
        return zh if self.zh else en

    def build(self):
        panel = tk.Frame(self.root, bg=BG, padx=25, pady=20)
        panel.pack(fill="both", expand=True)
        panel.columnconfigure(0, weight=1)
        panel.rowconfigure(4, weight=1)
        tk.Label(panel, text="RowVista", fg=ACCENT, bg=BG, font=("Helvetica", 20, "bold")).grid(
            row=0, column=0, sticky="w"
        )
        tk.Label(
            panel,
            text=self.t("Compare two local tables by key", "按主键核对两份本地表格"),
            fg=MUTED,
            bg=BG,
        ).grid(row=0, column=0, sticky="e")
        for i, title in enumerate([self.t("Before", "变更前"), self.t("After", "变更后")]):
            row = tk.Frame(panel, bg="white", padx=12, pady=11)
            row.grid(row=i + 1, column=0, sticky="ew", pady=(10, 0))
            tk.Label(
                row,
                text=title,
                width=10,
                anchor="w",
                bg="white",
                fg=INK,
                font=("Helvetica", 11, "bold"),
            ).pack(side="left")
            button = ttk.Button(
                row, text=self.t("Choose file…", "选择文件…"), command=lambda pos=i: self.pick(pos)
            )
            button.pack(side="right")
            name = tk.Label(row, bg="white", fg=MUTED, anchor="w")
            name.pack(fill="x", side="left", expand=True, padx=8)
            self.file_buttons.append((name, button))
        message = self.t(
            "Select one or more key columns. Click a column again to deselect.",
            "主键可多选。再次点击列名取消选择。",
        )
        tk.Label(panel, text=message, bg=BG, fg=MUTED).grid(
            row=3, column=0, sticky="w", pady=(18, 8)
        )
        columns = tk.Frame(panel, bg=BG)
        columns.grid(row=4, column=0, sticky="nsew")
        columns.rowconfigure(0, weight=1)
        titles = [
            self.t("Key · required", "主键 · 必选"),
            self.t("Mask values", "脱敏列"),
            self.t("Ignore changes", "忽略列"),
        ]
        for i, title in enumerate(titles):
            columns.columnconfigure(i, weight=1, uniform="fields")
            area = tk.Frame(columns, bg="white", padx=10, pady=8)
            area.grid(row=0, column=i, sticky="nsew", padx=(0, 9 if i < 2 else 0))
            tk.Label(
                area, text=title, anchor="w", bg="white", fg=INK, font=("Helvetica", 11, "bold")
            ).pack(fill="x", pady=(0, 7))
            choices = tk.Listbox(
                area,
                selectmode=tk.MULTIPLE,
                exportselection=False,
                relief="flat",
                highlightthickness=1,
                highlightbackground="#e0e5ed",
                selectbackground=ACCENT,
                selectforeground="white",
                fg=INK,
                bg="white",
                width=14,
                height=5,
            )
            bar = ttk.Scrollbar(area, orient="vertical", command=choices.yview)
            scroll = ttk.Scrollbar(area, orient="horizontal", command=choices.xview)
            choices.configure(yscrollcommand=bar.set, xscrollcommand=scroll.set)
            scroll.pack(side="bottom", fill="x")
            bar.pack(side="right", fill="y")
            choices.pack(side="left", fill="both", expand=True)
            self.selectors.append(choices)
        self.opt_in = tk.Checkbutton(
            panel,
            variable=self.samples,
            bg=BG,
            activebackground=BG,
            fg=INK,
            text=self.t(
                "Include sample values (up to 100 rows per type). Check masks first.",
                "包含样本值（每类最多 100 行），请先确认需要脱敏的列。",
            ),
        )
        self.opt_in.grid(row=5, column=0, sticky="w", pady=10)
        actions = tk.Frame(panel, bg=BG)
        actions.grid(row=6, column=0, sticky="ew")
        self.save_button = ttk.Button(
            actions, text=self.t("Save HTML…", "保存报告…"), command=self.choose_output
        )
        self.save_button.pack(side="right")
        self.open_button = ttk.Button(
            actions,
            text=self.t("Open report", "打开报告"),
            command=self.open_result,
            state="disabled",
        )
        self.open_button.pack(side="right", padx=8)
        tk.Label(
            actions,
            textvariable=self.status,
            bg=BG,
            fg=MUTED,
            anchor="w",
            justify="left",
            wraplength=390,
        ).pack(side="left", fill="x", expand=True)

    def pick(self, position):
        name = filedialog.askopenfilename(
            parent=self.root,
            filetypes=[("CSV / TSV", "*.csv *.tsv *.gz"), (self.t("All", "所有文件"), "*")],
        )
        if name:
            self.set_input(position, Path(name))

    def set_input(self, position, path):
        try:
            columns = read_header(path)
        except (Problem, *FILE_ERRORS):
            self.status.set(
                self.t("Check the file type, encoding and header.", "请检查文件类型、编码及表头。")
            )
            return
        self.paths[position] = path
        self.headers[position] = columns
        self.refresh()

    def refresh(self):
        for path, (label, _) in zip(self.paths, self.file_buttons, strict=True):
            label.configure(text=path.name if path else "CSV, TSV, CSV.GZ, TSV.GZ")
        left, right = self.headers
        right_set = set(right)
        both = [k for k in left if k in right_set]
        union = list(dict.fromkeys(left + right))
        for box, names in zip(self.selectors, [both, union, union], strict=True):
            box.delete(0, tk.END)
            if names:
                box.insert(tk.END, *names)
        self.samples.set(False)
        self.result = None
        self.open_button.configure(state="disabled")
        self.save_button.configure(state="normal" if both else "disabled")
        if not all(self.paths):
            self.status.set(self.t("Choose two UTF-8 files.", "请选择两个 UTF-8 文件。"))
        elif not both:
            self.status.set(self.t("The files share no columns.", "两个文件没有同名列。"))
        else:
            self.status.set(self.t("Only counts and headers by default.", "默认仅导出统计和列名。"))

    def choose_output(self):
        path = filedialog.asksaveasfilename(
            parent=self.root,
            defaultextension=".html",
            filetypes=[("HTML", "*.html")],
            initialfile="review.html",
            confirmoverwrite=False,
        )
        if path:
            self.save(Path(path))

    def save(self, path):
        if self.busy or not all(self.paths):
            return
        if path.suffix.lower() not in (".html", ".htm") or path.exists() or path.is_symlink():
            self.status.set(self.t("Choose a new HTML filename.", "请使用尚不存在的 HTML 文件名。"))
            return
        keys, mask, ignore = ([box.get(i) for i in box.curselection()] for box in self.selectors)
        if not keys or set(keys) & set(ignore):
            self.status.set(
                self.t(
                    "Select a key and leave it out of Ignore.",
                    "请选择主键，且不要在忽略列中选择主键。",
                )
            )
            return
        rules = Policy.load(None, keys=keys, mask=mask, ignore=ignore)
        src = Files(*self.paths, headers=tuple(self.headers))
        self.set_busy(True)
        self.status.set(self.t("Comparing locally…", "正在本地核对…"))
        job = self.worker.submit(
            review, src, rules, {"html": path}, limit=100 if self.samples.get() else 0
        )
        self.root.after(80, self.finish, job, path)

    def set_busy(self, value):
        self.busy = value
        self.result = None
        self.open_button.configure(state="disabled")
        for button in [
            self.save_button,
            self.opt_in,
            *self.selectors,
            *(b for _, b in self.file_buttons),
        ]:
            button.configure(state="disabled" if value else "normal")

    def finish(self, job, path):
        if not job.done():
            self.root.after(80, self.finish, job, path)
            return
        self.set_busy(False)
        # Re-raising a worker exception here attaches this Tk frame to the
        # traceback. The resulting cycle can be collected on the next worker.
        error = job.exception()
        if isinstance(error, Problem):
            self.status.set(str(error))
        elif isinstance(error, FILE_ERRORS):
            self.status.set(
                self.t(
                    "Check input data, output permissions and disk space.",
                    "请检查输入数据、写入权限和磁盘空间。",
                )
            )
        elif error is not None:
            self.status.set(
                self.t("Comparison failed", "比较失败") + " (" + type(error).__name__ + ")"
            )
        else:
            c = job.result()["counts"]
            self.result = path
            self.open_button.configure(state="normal")
            self.status.set(
                self.t("Saved", "已保存") + f"   +{c['added']}  −{c['removed']}  ~{c['changed']}"
            )

    def open_result(self):
        if self.result and self.result.is_file():
            webbrowser.open(self.result.absolute().as_uri())

    def close(self):
        if self.busy:
            self.status.set(
                self.t("Finish writing the report before closing.", "正在写入，请在完成后关闭。")
            )
            return
        self.worker.shutdown(wait=True)
        self.root.destroy()


def launch(language: str | None):
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        raise Problem("desktop requires a graphical session") from exc
    default = locale.getlocale()[0] or "en"
    Desktop(root, language or ("zh" if default.lower().startswith("zh") else "en"))
    root.mainloop()
