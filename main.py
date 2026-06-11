from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, ttk

from converter import (
    SUPPORTED_INPUT_EXTENSIONS,
    ImageConverter,
    discover_images,
)

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD

    DND_AVAILABLE = True
except ImportError:
    DND_FILES = None
    TkinterDnD = None
    DND_AVAILABLE = False


APP_TITLE = "Conversor de Imagens"
APP_MIN_SIZE = (600, 500)
FORMAT_OPTIONS = ["PNG", "JPG", "WebP", "TIFF", "BMP"]


class ConverterApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title(APP_TITLE)
        self.root.minsize(*APP_MIN_SIZE)

        self.converter = ImageConverter()
        self.selected_files: list[Path] = []
        self.destination_dir: Path | None = None
        self.last_destination_dir: Path | None = None
        self.worker_thread: threading.Thread | None = None
        self.result_queue: queue.Queue[tuple] = queue.Queue()

        self.output_format = tk.StringVar(value="PNG")
        self.quality = tk.DoubleVar(value=90)
        self.selection_text = tk.StringVar(value="Nenhum arquivo selecionado")
        self.destination_text = tk.StringVar(value="Destino: mesma pasta do arquivo original")
        self.counter_text = tk.StringVar(value="0 de 0 arquivos convertidos")

        self._icon_image: tk.PhotoImage | None = None

        self._configure_style()
        self._build_ui()
        self._load_icon()
        self._setup_drag_and_drop()
        self._update_quality_state()
        self._update_action_state()

    def _configure_style(self) -> None:
        style = ttk.Style(self.root)
        if "clam" in style.theme_names():
            style.theme_use("clam")

        style.configure("TButton", padding=(10, 6))
        style.configure("Primary.TButton", padding=(12, 7))
        style.configure("Title.TLabel", font=("Segoe UI", 16, "bold"))
        style.configure("Subtle.TLabel", foreground="#475569")
        style.configure("Counter.TLabel", font=("Segoe UI", 10, "bold"))

    def _build_ui(self) -> None:
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)

        main = ttk.Frame(self.root, padding=16)
        main.grid(row=0, column=0, sticky="nsew")
        main.columnconfigure(0, weight=1)
        main.rowconfigure(5, weight=1)

        header = ttk.Frame(main)
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(0, weight=1)
        ttk.Label(header, text=APP_TITLE, style="Title.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(
            header,
            text="HEIC, HEIF, JPG, PNG, WebP, TIFF e BMP",
            style="Subtle.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(3, 0))

        controls = ttk.Frame(main)
        controls.grid(row=1, column=0, sticky="ew", pady=(16, 10))
        controls.columnconfigure(0, weight=1)
        controls.columnconfigure(1, weight=1)
        controls.columnconfigure(2, weight=1)

        ttk.Button(
            controls,
            text="Selecionar arquivos",
            command=self.select_files,
        ).grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ttk.Button(
            controls,
            text="Selecionar pasta",
            command=self.select_folder,
        ).grid(row=0, column=1, sticky="ew", padx=8)
        ttk.Button(
            controls,
            text="Limpar lista",
            command=self.clear_selection,
        ).grid(row=0, column=2, sticky="ew", padx=(8, 0))

        ttk.Label(main, textvariable=self.selection_text, style="Subtle.TLabel").grid(
            row=2, column=0, sticky="ew", pady=(0, 10)
        )

        options = ttk.Frame(main)
        options.grid(row=3, column=0, sticky="ew")
        options.columnconfigure(1, weight=1)
        options.columnconfigure(3, weight=1)

        ttk.Label(options, text="Formato de saida").grid(row=0, column=0, sticky="w")
        self.format_combo = ttk.Combobox(
            options,
            textvariable=self.output_format,
            values=FORMAT_OPTIONS,
            state="readonly",
            width=10,
        )
        self.format_combo.grid(row=0, column=1, sticky="w", padx=(8, 24))
        self.format_combo.bind("<<ComboboxSelected>>", self._on_format_changed)

        ttk.Label(options, text="Qualidade JPG").grid(row=0, column=2, sticky="w")
        quality_frame = ttk.Frame(options)
        quality_frame.grid(row=0, column=3, sticky="ew", padx=(8, 0))
        quality_frame.columnconfigure(0, weight=1)
        self.quality_scale = ttk.Scale(
            quality_frame,
            from_=1,
            to=100,
            variable=self.quality,
            command=self._on_quality_changed,
        )
        self.quality_scale.grid(row=0, column=0, sticky="ew")
        self.quality_label = ttk.Label(quality_frame, text="90", width=4)
        self.quality_label.grid(row=0, column=1, sticky="e", padx=(8, 0))

        destination = ttk.Frame(main)
        destination.grid(row=4, column=0, sticky="ew", pady=(12, 10))
        destination.columnconfigure(0, weight=1)
        ttk.Button(
            destination,
            text="Escolher destino",
            command=self.select_destination,
        ).grid(row=0, column=0, sticky="w")
        ttk.Label(
            destination,
            textvariable=self.destination_text,
            style="Subtle.TLabel",
        ).grid(row=1, column=0, sticky="ew", pady=(6, 0))

        log_frame = ttk.Frame(main)
        log_frame.grid(row=5, column=0, sticky="nsew")
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(1, weight=1)
        ttk.Label(log_frame, text="Log").grid(row=0, column=0, sticky="w")
        self.log_text = scrolledtext.ScrolledText(
            log_frame,
            height=10,
            wrap="word",
            state="disabled",
            font=("Consolas", 10),
        )
        self.log_text.grid(row=1, column=0, sticky="nsew", pady=(4, 0))
        self.log_text.tag_configure("success", foreground="#047857")
        self.log_text.tag_configure("error", foreground="#b91c1c")
        self.log_text.tag_configure("info", foreground="#334155")

        footer = ttk.Frame(main)
        footer.grid(row=6, column=0, sticky="ew", pady=(12, 0))
        footer.columnconfigure(0, weight=1)
        footer.columnconfigure(1, weight=0)
        footer.columnconfigure(2, weight=0)

        self.progress = ttk.Progressbar(footer, mode="determinate")
        self.progress.grid(row=0, column=0, sticky="ew", padx=(0, 12))
        ttk.Label(footer, textvariable=self.counter_text, style="Counter.TLabel").grid(
            row=0, column=1, sticky="e", padx=(0, 12)
        )
        self.open_destination_button = ttk.Button(
            footer,
            text="Abrir destino",
            command=self.open_destination,
            state="disabled",
        )
        self.open_destination_button.grid(row=0, column=2, sticky="e", padx=(0, 8))
        self.convert_button = ttk.Button(
            footer,
            text="Converter",
            style="Primary.TButton",
            command=self.start_conversion,
        )
        self.convert_button.grid(row=0, column=3, sticky="e")

    def _load_icon(self) -> None:
        assets_dir = Path(__file__).resolve().parent / "assets"
        png_icon_path = assets_dir / "app_icon.png"
        ico_icon_path = assets_dir / "app_icon.ico"
        if not png_icon_path.exists():
            return

        try:
            if sys.platform.startswith("win") and ico_icon_path.exists():
                self.root.iconbitmap(default=str(ico_icon_path))
            self._icon_image = tk.PhotoImage(file=str(png_icon_path))
            self.root.iconphoto(True, self._icon_image)
        except tk.TclError:
            self._append_log("Nao foi possivel carregar o icone do app.", "error")

    def _setup_drag_and_drop(self) -> None:
        if not DND_AVAILABLE:
            return

        self.root.drop_target_register(DND_FILES)
        self.root.dnd_bind("<<Drop>>", self._on_drop)
        self._append_log("Arraste arquivos ou pastas para a janela para adicionar.", "info")

    def select_files(self) -> None:
        filetypes = [
            (
                "Imagens suportadas",
                "*.heic *.heif *.jpg *.jpeg *.png *.webp *.tiff *.tif *.bmp",
            ),
            ("Todos os arquivos", "*.*"),
        ]
        selected = filedialog.askopenfilenames(
            title="Selecionar imagens",
            filetypes=filetypes,
        )
        self._add_paths(Path(path) for path in selected)

    def select_folder(self) -> None:
        folder = filedialog.askdirectory(title="Selecionar pasta com imagens")
        if not folder:
            return

        images = discover_images(Path(folder))
        self._add_paths(images)
        self._append_log(
            f"{len(images)} arquivo(s) suportado(s) encontrado(s) em {folder}.",
            "info",
        )

    def select_destination(self) -> None:
        folder = filedialog.askdirectory(title="Escolher pasta de destino")
        if not folder:
            return

        self.destination_dir = Path(folder)
        self.destination_text.set(f"Destino: {self.destination_dir}")
        self.open_destination_button.configure(state="normal")

    def clear_selection(self) -> None:
        if self.worker_thread and self.worker_thread.is_alive():
            return

        self.selected_files.clear()
        self.progress.configure(value=0, maximum=0)
        self.counter_text.set("0 de 0 arquivos convertidos")
        self._update_selection_label()
        self._update_action_state()
        self._append_log("Lista de arquivos limpa.", "info")

    def start_conversion(self) -> None:
        if not self.selected_files:
            messagebox.showwarning(APP_TITLE, "Selecione arquivos antes de converter.")
            return

        if self.worker_thread and self.worker_thread.is_alive():
            return

        output_format = self.output_format.get().upper()
        quality = int(round(self.quality.get()))
        files = list(self.selected_files)
        destination = self.destination_dir

        self.progress.configure(value=0, maximum=len(files))
        self.counter_text.set(f"0 de {len(files)} arquivos convertidos")
        self.open_destination_button.configure(state="disabled")
        self.convert_button.configure(state="disabled")
        self._set_selection_buttons_state("disabled")
        self._append_log(
            f"Iniciando conversao de {len(files)} arquivo(s) para {output_format}.",
            "info",
        )

        self.worker_thread = threading.Thread(
            target=self._conversion_worker,
            args=(files, output_format, destination, quality),
            daemon=True,
        )
        self.worker_thread.start()
        self.root.after(100, self._process_queue)

    def open_destination(self) -> None:
        folder = self.destination_dir or self.last_destination_dir
        if not folder:
            return

        try:
            if sys.platform.startswith("win"):
                os.startfile(folder)  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.run(["open", str(folder)], check=False)
            else:
                subprocess.run(["xdg-open", str(folder)], check=False)
        except OSError as exc:
            messagebox.showerror(APP_TITLE, f"Nao foi possivel abrir a pasta:\n{exc}")

    def _conversion_worker(
        self,
        files: list[Path],
        output_format: str,
        destination: Path | None,
        quality: int,
    ) -> None:
        success_count = 0
        error_count = 0
        last_destination: Path | None = destination

        for index, file_path in enumerate(files, start=1):
            result = self.converter.convert_image(
                file_path,
                output_format,
                destination,
                quality,
            )

            if result.success:
                success_count += 1
                if result.output_path:
                    last_destination = result.output_path.parent
            else:
                error_count += 1

            self.result_queue.put(
                ("result", result, index, len(files), success_count, error_count)
            )

        self.result_queue.put(("done", last_destination, success_count, error_count))

    def _process_queue(self) -> None:
        try:
            while True:
                event = self.result_queue.get_nowait()
                event_type = event[0]

                if event_type == "result":
                    _, result, processed, total, success_count, error_count = event
                    self.progress.configure(value=processed)
                    suffix = f" | {error_count} erro(s)" if error_count else ""
                    self.counter_text.set(
                        f"{success_count} de {total} arquivos convertidos{suffix}"
                    )
                    self._append_log(
                        result.message,
                        "success" if result.success else "error",
                    )
                elif event_type == "done":
                    _, last_destination, success_count, error_count = event
                    self.last_destination_dir = last_destination
                    self._finish_conversion(success_count, error_count)
        except queue.Empty:
            pass

        if self.worker_thread and self.worker_thread.is_alive():
            self.root.after(100, self._process_queue)
        else:
            self._update_action_state()

    def _finish_conversion(self, success_count: int, error_count: int) -> None:
        self._set_selection_buttons_state("normal")
        self._update_action_state()
        if self.last_destination_dir:
            self.open_destination_button.configure(state="normal")

        self._append_log(
            f"Conversao finalizada: {success_count} sucesso(s), {error_count} erro(s).",
            "info",
        )

    def _add_paths(self, paths: Iterable[Path]) -> None:
        added = 0
        seen = {path.resolve() for path in self.selected_files if path.exists()}

        for path in paths:
            path = path.expanduser()
            candidates = discover_images(path) if path.is_dir() else [path]

            for candidate in candidates:
                if candidate.suffix.lower() not in SUPPORTED_INPUT_EXTENSIONS:
                    continue

                resolved = candidate.resolve()
                if resolved in seen:
                    continue

                self.selected_files.append(candidate)
                seen.add(resolved)
                added += 1

        if added:
            self._append_log(f"{added} arquivo(s) adicionado(s).", "info")
        self._update_selection_label()
        self._update_action_state()

    def _on_drop(self, event: tk.Event) -> None:
        dropped_items = self.root.tk.splitlist(event.data)
        self._add_paths(Path(item) for item in dropped_items)

    def _on_format_changed(self, _event: tk.Event | None = None) -> None:
        self._update_quality_state()

    def _on_quality_changed(self, value: str) -> None:
        self.quality_label.configure(text=str(int(round(float(value)))))

    def _update_quality_state(self) -> None:
        is_jpg = self.output_format.get().upper() == "JPG"
        state = "normal" if is_jpg else "disabled"
        self.quality_scale.configure(state=state)

    def _update_selection_label(self) -> None:
        count = len(self.selected_files)
        if count == 0:
            self.selection_text.set("Nenhum arquivo selecionado")
        elif count == 1:
            self.selection_text.set(f"1 arquivo selecionado: {self.selected_files[0].name}")
        else:
            self.selection_text.set(f"{count} arquivos selecionados")

    def _update_action_state(self) -> None:
        is_busy = bool(self.worker_thread and self.worker_thread.is_alive())
        state = "normal" if self.selected_files and not is_busy else "disabled"
        self.convert_button.configure(state=state)

    def _set_selection_buttons_state(self, state: str) -> None:
        for child in self.root.winfo_children():
            self._set_frame_buttons_state(child, state)
        self.convert_button.configure(state="disabled")
        self.open_destination_button.configure(
            state="normal" if self.last_destination_dir and state == "normal" else "disabled"
        )

    def _set_frame_buttons_state(self, widget: tk.Widget, state: str) -> None:
        if isinstance(widget, ttk.Button) and widget is not self.convert_button:
            widget.configure(state=state)

        for child in widget.winfo_children():
            self._set_frame_buttons_state(child, state)

    def _append_log(self, message: str, tag: str = "info") -> None:
        self.log_text.configure(state="normal")
        self.log_text.insert("end", f"{message}\n", tag)
        self.log_text.see("end")
        self.log_text.configure(state="disabled")


def create_root() -> tk.Tk:
    if DND_AVAILABLE and TkinterDnD is not None:
        return TkinterDnD.Tk()
    return tk.Tk()


def main() -> None:
    root = create_root()
    ConverterApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
