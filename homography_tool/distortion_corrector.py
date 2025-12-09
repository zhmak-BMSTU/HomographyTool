import numpy as np
import cv2
import tkinter as tk
from PIL import Image, ImageTk

class DistortionCorrector(tk.Toplevel):
    def __init__(self, master, parent_tool):
        super().__init__(master)
        self.title("Коррекция дисторсии исходного изображения")
        self.parent_tool = parent_tool

        if parent_tool.src_img_cv is None:
            messagebox.showerror("Ошибка", "Сначала загрузите исходное изображение (Source).")
            self.destroy()
            return

        self.original_img = parent_tool.src_img_cv.copy()
        self.h, self.w, _ = self.original_img.shape
        self.current_corrected_img = self.original_img

        main_frame = tk.Frame(self)
        main_frame.pack(fill=tk.BOTH, expand=True)

        slider_panel = tk.Frame(main_frame)
        slider_panel.pack(side=tk.LEFT, fill=tk.Y, padx=10, pady=10)

        self.image_label = tk.Label(main_frame)
        self.image_label.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=10, pady=10)
        self.tk_img = None

        self.create_sliders(slider_panel)

        btn_frame = tk.Frame(self)
        btn_frame.pack(fill=tk.X, pady=10)
        tk.Button(btn_frame, text="Применить и закрыть", command=self.apply_correction, bg="#ddffdd").pack(side=tk.LEFT,
                                                                                                           padx=10)
        tk.Button(btn_frame, text="Сбросить параметры", command=self.reset_sliders).pack(side=tk.LEFT, padx=10)
        tk.Button(btn_frame, text="Отмена", command=self.destroy).pack(side=tk.LEFT, padx=10)

        self.update_image(0)

    def create_slider_row(self, parent, name, from_, to, initial_value, callback):
        frame = tk.Frame(parent)
        frame.pack(fill=tk.X, pady=2)

        tk.Label(frame, text=f"{name}:", width=15, anchor="w").pack(side=tk.LEFT)

        slider = tk.Scale(
            frame,
            from_=from_, to=to,
            orient=tk.HORIZONTAL,
            length=300,
            resolution=1,
            command=callback
        )
        slider.set(initial_value)
        slider.pack(side=tk.LEFT, fill=tk.X, expand=True)
        return slider

    def create_sliders(self, parent):
        tk.Label(parent, text="--- Радиальная дисторсия (K) ---", fg="blue").pack(pady=(10, 5))
        self.k1_slider = self.create_slider_row(parent, "k1 (x1e-3)", 0, 2000, 1000, self.update_image)
        self.k2_slider = self.create_slider_row(parent, "k2 (x1e-4)", 0, 2000, 1000, self.update_image)
        self.k3_slider = self.create_slider_row(parent, "k3 (x1e-6)", 0, 2000, 1000, self.update_image)

        tk.Label(parent, text="--- Тангенциальная дисторсия (P) ---", fg="blue").pack(pady=(10, 5))
        self.p1_slider = self.create_slider_row(parent, "p1 (x1e-4)", 0, 2000, 1000, self.update_image)
        self.p2_slider = self.create_slider_row(parent, "p2 (x1e-4)", 0, 2000, 1000, self.update_image)

        tk.Label(parent, text="--- Фокус (fx, fy) ---", fg="blue").pack(pady=(10, 5))
        self.fx_slider = self.create_slider_row(parent, "fx (%)", 50, 300, 100, self.update_image)
        self.fy_slider = self.create_slider_row(parent, "fy (%)", 50, 300, 100, self.update_image)

        tk.Label(parent, text="--- Главная точка (cx, cy) ---", fg="blue").pack(pady=(10, 5))
        self.cx_slider = self.create_slider_row(parent, "cx (пикс)", 0, self.w, self.w // 2, self.update_image)
        self.cy_slider = self.create_slider_row(parent, "cy (пикс)", 0, self.h, self.h // 2, self.update_image)

    def reset_sliders(self):
        self.k1_slider.set(1000)
        self.k2_slider.set(1000)
        self.k3_slider.set(1000)
        self.p1_slider.set(1000)
        self.p2_slider.set(1000)
        self.fx_slider.set(100)
        self.fy_slider.set(100)
        self.cx_slider.set(self.w // 2)
        self.cy_slider.set(self.h // 2)

    def update_image(self, val):
        k1 = (self.k1_slider.get() - 1000) / 1000.0
        k2 = (self.k2_slider.get() - 1000) / 10000.0
        p1 = (self.p1_slider.get() - 1000) / 10000.0
        p2 = (self.p2_slider.get() - 1000) / 10000.0
        k3 = (self.k3_slider.get() - 1000) / 1000000.0

        dist_coeffs = np.array([k1, k2, p1, p2, k3], dtype=np.float64)

        fx_pct = self.fx_slider.get()
        fy_pct = self.fy_slider.get()
        fx = max(1.0, self.w * fx_pct / 100.0)
        fy = max(1.0, self.w * fy_pct / 100.0)

        cx = self.cx_slider.get()
        cy = self.cy_slider.get()

        camera_matrix = np.array([[fx, 0.0, cx],
                                  [0.0, fy, cy],
                                  [0.0, 0.0, 1.0]], dtype=np.float64)

        new_cam_mtx, roi = cv2.getOptimalNewCameraMatrix(camera_matrix, dist_coeffs, (self.w, self.h), 1,
                                                         (self.w, self.h))

        corrected_img_cv = cv2.undistort(self.original_img, camera_matrix, dist_coeffs, None, new_cam_mtx)

        pil_img = Image.fromarray(corrected_img_cv)
        pil_img.thumbnail((700, 700))
        self.tk_img = ImageTk.PhotoImage(pil_img)
        self.image_label.config(image=self.tk_img)
        self.image_label.image = self.tk_img

        self.current_corrected_img = corrected_img_cv

        print(
            f"Distortion: k1={k1:.4f}, k2={k2:.5f}, k3={k3:.7f}, p1={p1:.5f}, p2={p2:.5f} | Camera: fx={fx:.2f}, fy={fy:.2f}, cx={cx:.2f}, cy={cy:.2f}")

    def apply_correction(self):
        if self.current_corrected_img is not None:
            self.parent_tool.src_img_cv = self.current_corrected_img
            self.parent_tool.refresh_canvas(0)
            print("\nУспешно применена скорректированная дисторсия к Source изображению.")
        self.destroy()