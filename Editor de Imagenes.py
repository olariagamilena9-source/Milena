import os
import io
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from email.message import EmailMessage
import smtplib
import winsound
from PIL import Image, ImageTk, ImageEnhance, ImageFilter, ImageOps


class EditorImagenes:

    def __init__(self, root):
        self.root = root
        self.root.title("Editor de Imágenes")
        self.root.geometry("1120x760")
        self.root.minsize(900, 620)
        self.root.configure(bg="#21152f")

        self.original = None
        self.current = None
        self.pending = None
        self.undo_stack = []
        self.redo_stack = []
        self.photo = None
        self.crop_start = None
        self.crop_rect = None
        self.display_info = None
        self.crop_mode = False
        self.last_save_path = None

        self._configure_style()
        self._build_menu()
        self._build_interface()
        self._update_buttons()
        self.root.protocol("WM_DELETE_WINDOW", self.root.destroy)

    # -------------------- Interfaz --------------------
    def _configure_style(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TScale", background="#21152f")
        style.configure("TProgressbar", troughcolor="#3b2a4d",
                        background="#c084fc")
        style.configure("TButton", font=("Segoe UI", 10), padding=6)

    def _build_menu(self):
        menu = tk.Menu(self.root, bg="#352044", fg="white",
                       activebackground="#8b5cf6", activeforeground="white")
        self.root.config(menu=menu)

        archivo = tk.Menu(menu, tearoff=0)
        archivo.add_command(label="Abrir imagen...", command=self.open_image)
        archivo.add_command(label="Guardar", command=self.save_image)
        archivo.add_command(label="Guardar como...", command=self.save_as)
        archivo.add_separator()
        archivo.add_command(label="Enviar por correo...", command=self.email_dialog)
        archivo.add_separator()
        archivo.add_command(label="Salir", command=self.root.destroy)
        menu.add_cascade(label="Archivo", menu=archivo)

        editar = tk.Menu(menu, tearoff=0)
        editar.add_command(label="Deshacer", command=self.undo, accelerator="Ctrl+Z")
        editar.add_command(label="Rehacer", command=self.redo, accelerator="Ctrl+Y")
        editar.add_separator()
        editar.add_command(label="Recortar (seleccionar con mouse)", command=self.start_crop)
        menu.add_cascade(label="Editar", menu=editar)

        imagen = tk.Menu(menu, tearoff=0)
        imagen.add_command(label="Voltear horizontal", command=lambda: self.preview_operation(
            "Voltear horizontal", lambda im: ImageOps.mirror(im)))
        imagen.add_command(label="Voltear vertical", command=lambda: self.preview_operation(
            "Voltear vertical", lambda im: ImageOps.flip(im)))
        imagen.add_separator()
        imagen.add_command(label="Rotar 90° izquierda", command=lambda: self.preview_operation(
            "Rotar 90° izquierda", lambda im: im.rotate(90, expand=True)))
        imagen.add_command(label="Rotar 90° derecha", command=lambda: self.preview_operation(
            "Rotar 90° derecha", lambda im: im.rotate(-90, expand=True)))
        imagen.add_command(label="Rotar 180°", command=lambda: self.preview_operation(
            "Rotar 180°", lambda im: im.rotate(180, expand=True)))
        imagen.add_separator()
        imagen.add_command(label="Escala de grises", command=lambda: self.preview_operation(
            "Escala de grises", lambda im: ImageOps.grayscale(im).convert("RGB")))
        imagen.add_command(label="Blanco y negro (umbral...)", command=self.threshold_dialog)
        menu.add_cascade(label="Imagen", menu=imagen)

        filtros = tk.Menu(menu, tearoff=0)
        filtros.add_command(label="Desenfoque", command=lambda: self.preview_operation(
            "Desenfoque", lambda im: im.filter(ImageFilter.BLUR)))
        filtros.add_command(label="Nitidez", command=lambda: self.preview_operation(
            "Nitidez", lambda im: im.filter(ImageFilter.SHARPEN)))
        filtros.add_command(label="Detección de bordes", command=lambda: self.preview_operation(
            "Detección de bordes", lambda im: ImageOps.grayscale(
                im).filter(ImageFilter.FIND_EDGES).convert("RGB")))
        filtros.add_command(label="Negativo", command=lambda: self.preview_operation(
            "Negativo", self._negative))
        filtros.add_command(label="Sepia", command=lambda: self.preview_operation(
            "Sepia", self._sepia))
        menu.add_cascade(label="Filtros", menu=filtros)

        ayuda = tk.Menu(menu, tearoff=0)
        ayuda.add_command(label="Acerca del programa", command=lambda: messagebox.showinfo(
            "Acerca de", "Editor de Imágenes\nPython + Tkinter + Pillow"))
        menu.add_cascade(label="Ayuda", menu=ayuda)

        self.root.bind("<Control-z>", lambda _e: self.undo())
        self.root.bind("<Control-y>", lambda _e: self.redo())

    def _build_interface(self):
        header = tk.Frame(self.root, bg="#21152f")
        header.pack(fill="x", padx=22, pady=(15, 8))
        tk.Label(header, text="✦ EDITOR DE IMÁGENES", bg="#21152f",
                 fg="#e9d5ff", font=("Segoe UI", 22, "bold")).pack(side="left")

        toolbar = tk.Frame(self.root, bg="#352044", padx=10, pady=8)
        toolbar.pack(fill="x", padx=20, pady=5)
        self._button(toolbar, "📂 Abrir", self.open_image).pack(side="left", padx=3)
        self._button(toolbar, "💾 Guardar como", self.save_as).pack(side="left", padx=3)
        self.undo_btn = self._button(toolbar, "↶ Deshacer", self.undo)
        self.undo_btn.pack(side="left", padx=3)
        self.redo_btn = self._button(toolbar, "↷ Rehacer", self.redo)
        self.redo_btn.pack(side="left", padx=3)
        self._button(toolbar, "✂ Recortar", self.start_crop).pack(side="left", padx=3)
        self._button(toolbar, "✉ Enviar", self.email_dialog).pack(side="right", padx=3)

        body = tk.Frame(self.root, bg="#21152f")
        body.pack(fill="both", expand=True, padx=20, pady=10)

        self.canvas_frame = tk.Frame(body, bg="#120d19", highlightthickness=1,
                                     highlightbackground="#70458c")
        self.canvas_frame.pack(side="left", fill="both", expand=True, padx=(0, 12))
        self.canvas = tk.Canvas(self.canvas_frame, bg="#120d19",
                                highlightthickness=0, cursor="crosshair")
        self.canvas.pack(fill="both", expand=True, padx=8, pady=8)
        self.canvas.bind("<Configure>", lambda _e: self._display_image())
        self.canvas.bind("<Button-1>", self._crop_click)
        self.canvas.bind("<B1-Motion>", self._crop_drag)
        self.canvas.bind("<ButtonRelease-1>", self._crop_release)

        panel = tk.Frame(body, bg="#352044", width=270, padx=13, pady=12)
        panel.pack(side="right", fill="y")
        panel.pack_propagate(False)
        tk.Label(panel, text="AJUSTES", bg="#352044", fg="#f3e8ff",
                 font=("Segoe UI", 13, "bold")).pack(anchor="w", pady=(0, 10))

        self.brightness = tk.DoubleVar(value=1.0)
        self.contrast = tk.DoubleVar(value=1.0)
        self.saturation = tk.DoubleVar(value=1.0)
        self._slider(panel, "Brillo", self.brightness)
        self._slider(panel, "Contraste", self.contrast)
        self._slider(panel, "Saturación", self.saturation)
        self._button(panel, "Vista previa de ajustes", self.preview_adjustments,
                     width=24).pack(fill="x", pady=(8, 4))
        self._button(panel, "Restablecer controles", self.reset_sliders,
                     width=24).pack(fill="x", pady=3)

        ttk.Separator(panel).pack(fill="x", pady=12)
        tk.Label(panel, text="OPERACIONES", bg="#352044", fg="#f3e8ff",
                 font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(0, 7))
        self._button(panel, "Escala de grises", lambda: self.preview_operation(
            "Escala de grises", lambda im: ImageOps.grayscale(im).convert("RGB"))).pack(fill="x", pady=2)
        self._button(panel, "Blanco y negro", self.threshold_dialog).pack(fill="x", pady=2)
        self._button(panel, "Desenfoque", lambda: self.preview_operation(
            "Desenfoque", lambda im: im.filter(ImageFilter.BLUR))).pack(fill="x", pady=2)
        self._button(panel, "Nitidez", lambda: self.preview_operation(
            "Nitidez", lambda im: im.filter(ImageFilter.SHARPEN))).pack(fill="x", pady=2)
        self._button(panel, "Bordes", lambda: self.preview_operation(
            "Bordes", lambda im: ImageOps.grayscale(
                im).filter(ImageFilter.FIND_EDGES).convert("RGB"))).pack(fill="x", pady=2)
        self._button(panel, "Negativo", lambda: self.preview_operation(
            "Negativo", self._negative)).pack(fill="x", pady=2)
        self._button(panel, "Sepia", lambda: self.preview_operation(
            "Sepia", self._sepia)).pack(fill="x", pady=2)

        self.status = tk.StringVar(value="Abrí una imagen para comenzar.")
        tk.Label(self.root, textvariable=self.status, bg="#170f20", fg="#d8b4fe",
                 anchor="w", padx=15, pady=7).pack(fill="x", side="bottom")

    def _button(self, parent, text, command, width=None):
        return tk.Button(parent, text=text, command=command, width=width,
                         bg="#7c3aed", fg="white", activebackground="#a78bfa",
                         activeforeground="#1f1230", relief="flat",
                         font=("Segoe UI", 9, "bold"), cursor="hand2",
                         padx=8, pady=5)

    def _slider(self, parent, label, variable):
        tk.Label(parent, text=label, bg="#352044", fg="#e9d5ff",
                 font=("Segoe UI", 10)).pack(anchor="w", pady=(5, 0))
        ttk.Scale(parent, from_=0.0, to=2.0, variable=variable,
                  orient="horizontal").pack(fill="x", pady=(0, 3))
        value_label = tk.Label(parent, textvariable=tk.StringVar(value="1.00"),
                               bg="#352044", fg="#c4b5fd")
        value_label.pack(anchor="e")
        def update(*_):
            value_label.config(text=f"{variable.get():.2f}")
        variable.trace_add("write", update)

    # -------------------- Imagen y visualización --------------------
    def _require_image(self):
        if self.current is None:
            messagebox.showwarning("Sin imagen", "Primero tenés que abrir una imagen.")
            return False
        return True

    def open_image(self):
        path = filedialog.askopenfilename(
            title="Seleccionar imagen",
            filetypes=[("Imágenes", "*.jpg *.jpeg *.png *.bmp"),
                       ("Todos los archivos", "*.*")])
        if not path:
            return
        try:
            with Image.open(path) as img:
                img.load()
                if img.format not in ("JPEG", "PNG", "BMP"):
                    raise ValueError("Formato no soportado. Usá JPG, PNG o BMP.")
                loaded = ImageOps.exif_transpose(img).convert("RGB")
            self.original = loaded.copy()
            self.current = loaded.copy()
            self.undo_stack.clear()
            self.redo_stack.clear()
            self.pending = None
            self.last_save_path = None
            self.reset_sliders()
            self.crop_mode = False
            self._display_image()
            self._update_buttons()
            self.status.set(f"Imagen cargada: {os.path.basename(path)} · {loaded.width} × {loaded.height}")
        except Exception as exc:
            messagebox.showerror("No se pudo abrir", f"El archivo no es una imagen válida.\n\nDetalle: {exc}")

    def _display_image(self):
        self.canvas.delete("all")
        if self.current is None:
            self.canvas.create_text(max(100, self.canvas.winfo_width() // 2),
                                    max(100, self.canvas.winfo_height() // 2),
                                    text="✦\nAbrí una imagen para comenzar",
                                    fill="#a78bfa", font=("Segoe UI", 18),
                                    justify="center")
            return
        cw, ch = max(1, self.canvas.winfo_width() - 20), max(1, self.canvas.winfo_height() - 20)
        ratio = min(cw / self.current.width, ch / self.current.height)
        nw, nh = max(1, int(self.current.width * ratio)), max(1, int(self.current.height * ratio))
        preview = self.current.resize((nw, nh), Image.Resampling.LANCZOS)
        self.photo = ImageTk.PhotoImage(preview)
        x = (self.canvas.winfo_width() - nw) // 2
        y = (self.canvas.winfo_height() - nh) // 2
        self.canvas.create_image(x, y, anchor="nw", image=self.photo, tags="image")
        self.display_info = (x, y, nw, nh, ratio)

    def _update_buttons(self):
        if hasattr(self, "undo_btn"):
            self.undo_btn.config(state="normal" if self.undo_stack else "disabled")
            self.redo_btn.config(state="normal" if self.redo_stack else "disabled")

    def _sound(self):
        try:
            threading.Thread(target=winsound.MessageBeep, daemon=True).start()
        except Exception:
            pass

    # -------------------- Previsualización y confirmación --------------------
    def preview_operation(self, name, operation):
        if not self._require_image():
            return
        try:
            result = operation(self.current.copy())
            if result.mode not in ("RGB", "RGBA"):
                result = result.convert("RGB")
            self._show_preview(name, result)

        except Exception as exc:
            messagebox.showerror("Error al procesar", str(exc))

    def _show_preview(self, name, result):
        self.pending = result.copy()
        win = tk.Toplevel(self.root)
        win.title(f"Vista previa - {name}")
        win.configure(bg="#21152f")
        win.geometry("900x660")
        win.transient(self.root)

        tk.Label(win, text=f"Vista previa: {name}", bg="#21152f",
                 fg="#f3e8ff", font=("Segoe UI", 16, "bold")).pack(pady=10)

        # Botones en la parte inferior para garantizar que siempre sean visibles
        buttons = tk.Frame(win, bg="#21152f")
        buttons.pack(side="bottom", pady=15)

        def confirm():
            if self.pending is not None:
                self.undo_stack.append(self.current.copy())
                self.current = self.pending.copy()
                self.redo_stack.clear()
                self.pending = None
                self._display_image()
                self._update_buttons()
                self._sound()
                self.status.set(f"Operación aplicada: {name}")
            win.destroy()

        def cancel():
            self.pending = None
            win.destroy()
            self.status.set("Vista previa cancelada.")

        self._button(buttons, "✓ Confirmar", confirm, width=16).pack(side="left", padx=8)
        self._button(buttons, "Cancelar", cancel, width=16).pack(side="left", padx=8)

        compare = tk.Frame(win, bg="#21152f")
        compare.pack(fill="both", expand=True, padx=12, pady=8)
        self._preview_side(compare, "ANTES", self.current, 0)
        self._preview_side(compare, "DESPUÉS", result, 1)

        win.protocol("WM_DELETE_WINDOW", cancel)

    def _preview_side(self, parent, title, image, column):
        frame = tk.Frame(parent, bg="#352044", padx=8, pady=8)
        frame.pack(side="left", fill="both", expand=True, padx=5)
        tk.Label(frame, text=title, bg="#352044", fg="#d8b4fe",
                 font=("Segoe UI", 11, "bold")).pack()
        image_copy = image.copy()
        image_copy.thumbnail((400, 420), Image.Resampling.LANCZOS)
        photo = ImageTk.PhotoImage(image_copy)
        label = tk.Label(frame, image=photo, bg="#352044")
        label.image = photo
        label.pack(fill="both", expand=True, pady=5)

    def preview_adjustments(self):
        if not self._require_image():
            return
        b, c, s = self.brightness.get(), self.contrast.get(), self.saturation.get()
        def adjust(img):
            img = ImageEnhance.Brightness(img).enhance(b)
            img = ImageEnhance.Contrast(img).enhance(c)
            img = ImageEnhance.Color(img).enhance(s)
            return img
        self.preview_operation("Ajustes de brillo, contraste y saturación", adjust)

    def reset_sliders(self):
        self.brightness.set(1.0)
        self.contrast.set(1.0)
        self.saturation.set(1.0)

    def threshold_dialog(self):
        if not self._require_image():
            return
        value = simpledialog.askinteger("Umbral", "Elegí un umbral entre 0 y 255:",
                                        initialvalue=128, minvalue=0, maxvalue=255,
                                        parent=self.root)
        if value is None:
            return
        def binarize(img):
            gray = ImageOps.grayscale(img)
            return gray.point(lambda p: 255 if p >= value else 0).convert("RGB")
        self.preview_operation(f"Blanco y negro (umbral {value})", binarize)

    # -------------------- Filtros --------------------
    @staticmethod
    def _negative(img):
        return ImageOps.invert(img.convert("RGB"))

    @staticmethod
    def _sepia(img):
        gray = ImageOps.grayscale(img)
        return ImageOps.colorize(gray, "#24150d", "#f4d6a0").convert("RGB")

    # -------------------- Recorte con mouse --------------------
    def start_crop(self):
        if not self._require_image():
            return
        self.crop_mode = True
        self.crop_start = None
        if self.crop_rect:
            self.canvas.delete(self.crop_rect)
            self.crop_rect = None
        self.status.set("Recorte: arrastrá el mouse sobre la imagen y soltá para ver la vista previa.")

    def _crop_click(self, event):
        if not self.crop_mode or not self.display_info:
            return
        x, y, w, h, _ = self.display_info
        if x <= event.x <= x + w and y <= event.y <= y + h:
            self.crop_start = (event.x, event.y)
            if self.crop_rect:
                self.canvas.delete(self.crop_rect)
            self.crop_rect = self.canvas.create_rectangle(
                event.x, event.y, event.x, event.y,
                outline="#e9d5ff", width=2, dash=(5, 3))

    def _crop_drag(self, event):
        if self.crop_mode and self.crop_start and self.crop_rect:
            self.canvas.coords(self.crop_rect, self.crop_start[0],
                               self.crop_start[1], event.x, event.y)

    def _crop_release(self, event):
        if not self.crop_mode or not self.crop_start or not self.display_info:
            return
        x0, y0 = self.crop_start
        x, y, w, h, ratio = self.display_info
        left, right = sorted((max(x, min(x + w, x0)), max(x, min(x + w, event.x))))
        top, bottom = sorted((max(y, min(y + h, y0)), max(y, min(y + h, event.y))))
        self.crop_mode = False
        if self.crop_rect:
            self.canvas.delete(self.crop_rect)
            self.crop_rect = None
        if right - left < 3 or bottom - top < 3:
            self.status.set("Recorte cancelado: seleccioná un área más grande.")
            return
        box = (int((left - x) / ratio), int((top - y) / ratio),
               int((right - x) / ratio), int((bottom - y) / ratio))
        box = (max(0, box[0]), max(0, box[1]),
               min(self.current.width, box[2]), min(self.current.height, box[3]))
        self.preview_operation("Recortar", lambda im: im.crop(box))

    # -------------------- Historial --------------------
    def undo(self):
        if not self.undo_stack:
            self.status.set("No hay más cambios para deshacer.")
            return
        self.redo_stack.append(self.current.copy())
        self.current = self.undo_stack.pop()
        self._display_image()
        self._update_buttons()
        self._sound()
        self.status.set("Se deshizo el último cambio.")

    def redo(self):
        if not self.redo_stack:
            self.status.set("No hay cambios para rehacer.")
            return
        self.undo_stack.append(self.current.copy())
        self.current = self.redo_stack.pop()
        self._display_image()
        self._update_buttons()
        self._sound()
        self.status.set("Se rehizo el cambio.")

    # -------------------- Guardar --------------------
    def save_image(self):
        if not self._require_image():
            return
        if not getattr(self, "last_save_path", None):
            self.save_as()
            return
        self._save_to(self.last_save_path)

    def save_as(self):
        if not self._require_image():
            return
        path = filedialog.asksaveasfilename(
            title="Guardar imagen como",
            defaultextension=".png",
            filetypes=[("PNG", "*.png"), ("JPEG", "*.jpg"),
                       ("BMP", "*.bmp")])
        if not path:
            return
        self._save_to(path)

    def _save_to(self, path):
        try:
            ext = os.path.splitext(path)[1].lower()
            image = self.current.copy()
            if ext in (".jpg", ".jpeg"):
                image = image.convert("RGB")
                image.save(path, "JPEG", quality=95, optimize=True)
            elif ext == ".png":
                image.save(path, "PNG", optimize=True)
            elif ext == ".bmp":
                image.convert("RGB").save(path, "BMP")
            else:
                raise ValueError("Elegí un formato PNG, JPG o BMP.")
            self.last_save_path = path
            self.status.set(f"Imagen guardada: {os.path.basename(path)}")
            messagebox.showinfo("Guardado", "La imagen se guardó correctamente.")
        except Exception as exc:
            messagebox.showerror("Error al guardar", str(exc))

    # -------------------- Envío de Correo (Mensajería) --------------------
    def email_dialog(self):
        if not self._require_image():
            return

        COLOR_FONDO = "#2A0845"
        COLOR_TARJETA = "#3B155B"
        COLOR_TEXTO = "#FFFFFF"
        COLOR_ACCENTO = "#8E2DE2"
        COLOR_BOTON = "#4A154B"
        COLOR_ENTRADA = "#1D0533"

        win = tk.Toplevel(self.root)
        win.title("Aplicación de Mensajería")
        win.geometry("420x570")
        win.resizable(False, False)
        win.config(bg=COLOR_FONDO)
        win.transient(self.root)

        remitente_email = "olariagamilena0607@gmail.com"
        asunto_var = tk.StringVar(win)
        opcion_destinatario_var = tk.StringVar(win)

        LISTA_EMAILS = [
            "Seleccionar contactos: ",
            "fjcoronati@gmail.com",                 
            "Mfedullo@gmail.com",
            "Escribir manualmente / Otro"                    
        ]

        opcion_destinatario_var.set(LISTA_EMAILS[0])

        def seleccionar_email_menu(seleccion):
            if seleccion == "Escribir manualmente / Otro" or seleccion == LISTA_EMAILS[0]:
                entry_destinatario.delete(0, tk.END)
                entry_destinatario.config(state="normal")
            else:
                entry_destinatario.delete(0, tk.END)
                entry_destinatario.insert(0, seleccion)

        def enviar_email():
            correo_destino = entry_destinatario.get().strip()
            asunto_texto = asunto_var.get().strip()
            cuerpo_mensaje = mensaje_text.get(1.0, tk.END).strip()

            if not correo_destino or not asunto_texto or not cuerpo_mensaje:
                messagebox.showwarning("Campos Incompletos", "Por favor completa todos los campos antes de enviar.", parent=win)
                return

            try:
                # Generar adjunto con la imagen actual editada en memoria
                buffer = io.BytesIO()
                self.current.convert("RGB").save(buffer, format="PNG", optimize=True)
                data = buffer.getvalue()

                email = EmailMessage()
                email["From"] = remitente_email
                email["To"] = correo_destino
                email["Subject"] = asunto_texto
                email.set_content(cuerpo_mensaje)
                email.add_attachment(data, maintype="image", subtype="png", filename="imagen_editada.png")

                # Conexión SMTP SSL con Gmail
                smtp = smtplib.SMTP_SSL("smtp.gmail.com", 465)
                smtp.login(remitente_email, "waus elzx wvhh wouh")
                smtp.sendmail(remitente_email, correo_destino, email.as_string())
                smtp.quit()
                
                messagebox.showinfo("ÉXITO", f"El correo con la imagen se envió correctamente a:\n{correo_destino}", parent=win)
                win.destroy()
                self.status.set("Correo enviado correctamente.")

            except Exception as e:
                messagebox.showerror("ERROR DE ENVÍO", f"No se pudo enviar el correo:\n{e}", parent=win)

        # Título
        tk.Label(
            win,
            text="ENVIAR IMAGEN VÍA GMAIL",
            fg=COLOR_TEXTO,
            bg=COLOR_FONDO,
            font=("Arial", 14, "bold"),
            pady=10
        ).pack()

        # Banner del Remitente
        tk.Label(
            win,
            text=f"Remitente: {remitente_email}",
            fg="#D1C4E9",
            bg=COLOR_TARJETA,
            font=("Arial", 9, "bold"),
            padx=10,
            pady=4
        ).pack(pady=8)

        # Panel Contenedor de Entradas
        frame_form = tk.Frame(win, bg=COLOR_FONDO)
        frame_form.pack(padx=25, pady=5, fill="both", expand=True)

        # Menú Desplegable (OptionMenu)
        tk.Label(frame_form, text="Seleccionar Destinatario:", fg=COLOR_TEXTO, bg=COLOR_FONDO, font=("Arial", 9, "bold"), anchor="w").pack(fill="x")
        menu_emails = tk.OptionMenu(frame_form, opcion_destinatario_var, *LISTA_EMAILS, command=seleccionar_email_menu)
        menu_emails.config(bg=COLOR_TARJETA, fg="white", activebackground=COLOR_ACCENTO, activeforeground="white", highlightthickness=0, font=("Arial", 9))
        menu_emails["menu"].config(bg=COLOR_TARJETA, fg="white")
        menu_emails.pack(fill="x", pady=(2, 8))

        # Entrada Manual de Destinatario
        tk.Label(frame_form, text="Escribir correo destinatario:", fg=COLOR_TEXTO, bg=COLOR_FONDO, font=("Arial", 9, "bold"), anchor="w").pack(fill="x")
        entry_destinatario = tk.Entry(
            frame_form,
            bg=COLOR_ENTRADA,
            fg="white",
            insertbackground="white",
            relief="solid",
            bd=1,
            font=("Arial", 10)
        )
        entry_destinatario.pack(fill="x", pady=(2, 8))

        # Asunto
        tk.Label(frame_form, text="Asunto:", fg=COLOR_TEXTO, bg=COLOR_FONDO, font=("Arial", 9, "bold"), anchor="w").pack(fill="x")
        tk.Entry(
            frame_form,
            textvariable=asunto_var,
            bg=COLOR_ENTRADA,
            fg="white",
            insertbackground="white",
            relief="solid",
            bd=1,
            font=("Arial", 10)
        ).pack(fill="x", pady=(2, 8))

        # Mensaje
        tk.Label(frame_form, text="Mensaje:", fg=COLOR_TEXTO, bg=COLOR_FONDO, font=("Arial", 9, "bold"), anchor="w").pack(fill="x")
        mensaje_text = tk.Text(
            frame_form,
            height=3,
            bg=COLOR_ENTRADA,
            fg="white",
            insertbackground="white",
            relief="solid",
            bd=1,
            font=("Arial", 10)
        )
        mensaje_text.pack(fill="x", pady=(2, 10))

        # Botón de Envío
        tk.Button(
            win,
            text="ENVIAR CORREO",
            command=enviar_email,
            bg=COLOR_ACCENTO,
            fg="white",
            activebackground=COLOR_BOTON,
            activeforeground="white",
            font=("Arial", 11, "bold"),
            cursor="hand2",
            relief="flat",
            padx=15,
            pady=8
        ).pack(pady=(0, 15))


if __name__ == "__main__":
    root = tk.Tk()
    app = EditorImagenes(root)
    root.mainloop()