import tkinter as tk
from tkinter import filedialog, messagebox
import cv2
import win32clipboard
from PIL import Image, ImageTk
import io
import numpy as np

class ResultWindow(tk.Toplevel):
    def __init__(self, master, target_img, warped_img):
        super().__init__(master)
        self.title("Результат наложения (Зум: Колесо, Двигать: ПКМ)")
        self.geometry("800x880")

        self.target_img = target_img
        self.warped_img = warped_img

        # Режим: True = "overlay без фона", False = обычное смешивание
        self.overlay_without_background = False

        # Параметры просмотра
        self.zoom_level = 1.0
        self.offset_x = 0
        self.offset_y = 0
        self.drag_start_x = 0
        self.drag_start_y = 0
        self.current_display_img = None
        self.tk_img = None

        # 1. Панель управления
        control_frame = tk.Frame(self)
        control_frame.pack(fill=tk.X, pady=10, padx=10)

        # Ползунок прозрачности (активен только в обычном режиме)
        self.slider_label = tk.Label(control_frame, text="Прозрачность Target (обычный режим):", font=("Arial", 10))
        self.slider_label.pack(side=tk.LEFT, padx=5)

        self.slider = tk.Scale(
            control_frame,
            from_=0, to=100,
            orient=tk.HORIZONTAL,
            label="0% (Кадр) <--- | ---> 100% (Шаблон)",
            length=300,
            command=self.on_slider_change
        )
        self.slider.set(50)
        self.slider.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=10)

        # Кнопка переключения режима
        self.mode_button = tk.Button(
            control_frame,
            text="✅ Overlay без фона (target под warped)",
            command=self.toggle_overlay_mode,
            bg="#d0f0c0"
        )
        self.mode_button.pack(side=tk.LEFT, padx=10)

        # Кнопки сохранения
        tk.Button(control_frame, text="Сохранить в файл", command=self.save_image, bg="#e0e0ff").pack(side=tk.LEFT, padx=5)
        tk.Button(control_frame, text="Копировать в буфер (Full)", command=self.copy_to_clipboard, bg="#e0ffda").pack(side=tk.LEFT, padx=5)

        # 2. Холст
        self.image_canvas = tk.Canvas(self, bg="#333333")
        self.image_canvas.pack(expand=True, fill=tk.BOTH, padx=10, pady=(10, 0))

        self.image_canvas.bind("<MouseWheel>", self.on_zoom)
        self.image_canvas.bind("<ButtonPress-3>", self.on_drag_start)
        self.image_canvas.bind("<B3-Motion>", self.on_drag_move)

        self.update_display()

    def toggle_overlay_mode(self):
        self.overlay_without_background = not self.overlay_without_background
        if self.overlay_without_background:
            self.mode_button.config(text="🔁 Вернуться к смешиванию")
            self.slider.config(state="disabled")
            self.slider_label.config(text="Режим: Overlay без фона (target виден ТОЛЬКО вне warped)")
        else:
            self.mode_button.config(text="✅ Overlay без фона (target под warped)")
            self.slider.config(state="normal")
            self.slider_label.config(text="Прозрачность Target (обычный режим):")
        self.update_display()

    def on_slider_change(self, value):
        if not self.overlay_without_background:
            self.update_display()

    def update_display(self):
        if self.overlay_without_background:
            # Режим: target везде, кроме областей, где warped_img имеет данные
            mask = np.any(self.warped_img != [0, 0, 0], axis=2)
            result = self.target_img.copy()
            result[mask] = self.warped_img[mask]
            self.current_display_img = result
        else:
            # Обычный режим: линейное смешивание
            alpha_percent = int(self.slider.get())
            alpha = alpha_percent / 100.0
            beta = 1.0 - alpha
            self.current_display_img = cv2.addWeighted(self.target_img, alpha, self.warped_img, beta, 0.0)

        self.redraw_canvas()

    def redraw_canvas(self):
        if self.current_display_img is None:
            return

        img_data = self.current_display_img
        can_w = self.image_canvas.winfo_width()
        can_h = self.image_canvas.winfo_height()
        if can_w < 10 or can_h < 10:
            self.after(50, self.redraw_canvas)
            return

        h, w, _ = img_data.shape
        scale_w = can_w / w
        scale_h = can_h / h
        base_scale = min(scale_w, scale_h)
        final_scale = base_scale * self.zoom_level

        new_w = int(w * final_scale)
        new_h = int(h * final_scale)

        if new_w == 0 or new_h == 0:
            return

        resized = cv2.resize(img_data, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
        pil_img = Image.fromarray(resized)
        self.tk_img = ImageTk.PhotoImage(pil_img)

        if self.zoom_level == 1.0:
            self.offset_x = (can_w - new_w) // 2
            self.offset_y = (can_h - new_h) // 2

        self.image_canvas.delete("all")
        self.image_canvas.create_image(self.offset_x, self.offset_y, image=self.tk_img, anchor=tk.NW)
        self.image_canvas.image = self.tk_img

    def on_zoom(self, event):
        scale_factor = 1.1
        if event.delta > 0:
            self.zoom_level *= scale_factor
        elif event.delta < 0:
            self.zoom_level /= scale_factor
            if self.zoom_level < 1.0:
                self.zoom_level = 1.0
        self.redraw_canvas()

    def on_drag_start(self, event):
        self.drag_start_x = event.x
        self.drag_start_y = event.y

    def on_drag_move(self, event):
        if self.current_display_img is None:
            return
        dx = event.x - self.drag_start_x
        dy = event.y - self.drag_start_y
        self.offset_x += dx
        self.offset_y += dy
        self.drag_start_x = event.x
        self.drag_start_y = event.y
        self.redraw_canvas()

    def save_image(self):
        if self.current_display_img is None:
            messagebox.showerror("Ошибка", "Нет изображения для сохранения.")
            return

        file_path = filedialog.asksaveasfilename(
            defaultextension=".png",
            filetypes=[("PNG files", "*.png"), ("JPEG files", "*.jpg"), ("All files", "*.*")],
            title="Сохранить результат наложения"
        )

        if file_path:
            try:
                img_to_save = cv2.cvtColor(self.current_display_img, cv2.COLOR_RGB2BGR)
                cv2.imwrite(file_path, img_to_save)
                messagebox.showinfo("Сохранено", f"Изображение успешно сохранено в: {file_path}")
            except Exception as e:
                messagebox.showerror("Ошибка сохранения", f"Не удалось сохранить файл: {e}")

    def copy_to_clipboard(self):
        if self.current_display_img is None:
            messagebox.showerror("Ошибка", "Нет изображения для копирования.")
            return
        try:
            pil_img = Image.fromarray(self.current_display_img)
            output = io.BytesIO()
            pil_img.save(output, 'BMP')
            data = output.getvalue()[14:]  # Пропускаем заголовок BMP
            output.close()

            win32clipboard.OpenClipboard()
            win32clipboard.EmptyClipboard()
            win32clipboard.SetClipboardData(win32clipboard.CF_DIB, data)
            win32clipboard.CloseClipboard()
            messagebox.showinfo("Успех", "Изображение скопировано в буфер обмена.")
        except ImportError:
            messagebox.showerror("Ошибка", "Библиотека pywin32 не установлена.")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось скопировать: {e}")