import tkinter as tk
from tkinter import filedialog, messagebox
import cv2
import numpy as np
from PIL import Image, ImageTk

from .result_window import ResultWindow
from .distortion_corrector import DistortionCorrector

class HomographyTool:
    def __init__(self, root):
        self.root = root
        self.root.title("Инструмент ручной гомографии (Зум: Колесо, Двигать: ПКМ)")
        self.root.geometry("1400x700")

        self.src_img_cv = None
        self.dst_img_cv = None

        self.src_points = []
        self.dst_points = []

        self.history = []

        self.base_scale = [1.0, 1.0]
        self.zoom_level = [1.0, 1.0]
        self.offset_x = [0, 0]
        self.offset_y = [0, 0]

        self.drag_start_x = 0
        self.drag_start_y = 0

        control_frame = tk.Frame(root)
        control_frame.pack(side=tk.TOP, fill=tk.X, pady=5)

        tk.Button(control_frame, text="1. Загрузить кадр (Source)", command=self.load_src_image).pack(side=tk.LEFT,
                                                                                                      padx=10)
        tk.Button(control_frame, text="2. Загрузить шаблон (Target)", command=self.load_dst_image).pack(side=tk.LEFT,
                                                                                                        padx=10)

        tk.Button(control_frame,
                  text="Коррекция дисторсии (Source)",
                  command=self.launch_distortion_corrector,
                  bg="#ffe0e0").pack(side=tk.LEFT, padx=15)

        tk.Button(control_frame, text="Отменить точку (Ctrl+Z)", command=self.undo_last_point).pack(side=tk.LEFT,
                                                                                                    padx=10)
        tk.Button(control_frame, text="Сбросить всё", command=self.reset_points).pack(side=tk.LEFT, padx=10)

        tk.Button(control_frame, text="3. НАЛОЖИТЬ", command=self.compute_homography, bg="#ddffdd").pack(side=tk.LEFT,
                                                                                                         padx=20)

        lbl_hint = tk.Label(control_frame, text="Инструкция: Колесо - ЗУМ. ПКМ (зажать) - ДВИГАТЬ.", fg="blue")
        lbl_hint.pack(side=tk.RIGHT, padx=10)

        self.canvas_frame = tk.Frame(root)
        self.canvas_frame.pack(fill=tk.BOTH, expand=True)

        self.canvas_src = tk.Canvas(self.canvas_frame, bg="#333333", cursor="cross")
        self.canvas_src.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=2, pady=2)

        self.canvas_dst = tk.Canvas(self.canvas_frame, bg="#333333", cursor="cross")
        self.canvas_dst.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=2, pady=2)

        self.canvas_src.bind("<Button-1>", lambda e: self.on_click(e, 0))
        self.canvas_src.bind("<MouseWheel>", lambda e: self.on_zoom(e, 0))
        self.canvas_src.bind("<ButtonPress-3>", lambda e: self.on_drag_start(e))
        self.canvas_src.bind("<B3-Motion>", lambda e: self.on_drag_move(e, 0))

        self.canvas_dst.bind("<Button-1>", lambda e: self.on_click(e, 1))
        self.canvas_dst.bind("<MouseWheel>", lambda e: self.on_zoom(e, 1))
        self.canvas_dst.bind("<ButtonPress-3>", lambda e: self.on_drag_start(e))
        self.canvas_dst.bind("<B3-Motion>", lambda e: self.on_drag_move(e, 1))

        self.root.bind("<Control-z>", lambda e: self.undo_last_point())


    def launch_distortion_corrector(self):
        if self.src_img_cv is None:
            messagebox.showerror("Ошибка", "Сначала загрузите исходное изображение (Source).")
            return
        DistortionCorrector(self.root, self).grab_set()

    def imread_unicode(self, path):
        try:
            stream = np.fromfile(path, dtype=np.uint8)
            return cv2.imdecode(stream, cv2.IMREAD_COLOR)
        except Exception as e:
            print(f"Ошибка чтения: {e}")
            return None

    def load_src_image(self):
        path = filedialog.askopenfilename(title="Выберите исходное изображение")
        if not path: return
        img = self.imread_unicode(path)
        if img is None: return
        self.src_img_cv = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        self.src_points = []
        self.history = [h for h in self.history if h != 'src']
        self.zoom_level[0] = 1.0
        self.offset_x[0] = 0
        self.offset_y[0] = 0
        self.refresh_canvas(0)

    def load_dst_image(self):
        path = filedialog.askopenfilename(title="Выберите изображение-шаблон")
        if not path: return
        img = self.imread_unicode(path)
        if img is None: return
        self.dst_img_cv = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        self.dst_points = []
        self.history = [h for h in self.history if h != 'dst']
        self.zoom_level[1] = 1.0
        self.offset_x[1] = 0
        self.offset_y[1] = 0
        self.refresh_canvas(1)

    def refresh_canvas(self, idx):
        canvas = self.canvas_src if idx == 0 else self.canvas_dst
        img_data = self.src_img_cv if idx == 0 else self.dst_img_cv
        points = self.src_points if idx == 0 else self.dst_points

        if img_data is None: return

        can_w = canvas.winfo_width()
        can_h = canvas.winfo_height()
        if can_w < 10: can_w = 600
        if can_h < 10: can_h = 600

        h, w, _ = img_data.shape

        scale_w = can_w / w
        scale_h = can_h / h
        self.base_scale[idx] = min(scale_w, scale_h)

        final_scale = self.base_scale[idx] * self.zoom_level[idx]
        new_w = int(w * final_scale)
        new_h = int(h * final_scale)

        resized = cv2.resize(img_data, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
        pil_img = Image.fromarray(resized)
        tk_img = ImageTk.PhotoImage(pil_img)

        draw_x = 0
        draw_y = 0

        if new_w < can_w:
            draw_x = (can_w - new_w) // 2
            self.offset_x[idx] = draw_x
        else:
            draw_x = self.offset_x[idx]

        if new_h < can_h:
            draw_y = (can_h - new_h) // 2
            self.offset_y[idx] = draw_y
        else:
            draw_y = self.offset_y[idx]

        canvas.delete("all")
        canvas.image = tk_img
        canvas.create_image(draw_x, draw_y, image=tk_img, anchor=tk.NW)

        for i, pt in enumerate(points):
            screen_x = int(pt[0] * final_scale) + draw_x
            screen_y = int(pt[1] * final_scale) + draw_y
            self.draw_marker(canvas, screen_x, screen_y, i + 1)

    def on_zoom(self, event, idx):
        if (idx == 0 and self.src_img_cv is None) or (idx == 1 and self.dst_img_cv is None): return
        scale_factor = 1.1
        if event.delta > 0:
            self.zoom_level[idx] *= scale_factor
        elif event.delta < 0:
            self.zoom_level[idx] /= scale_factor
            if self.zoom_level[idx] < 1.0: self.zoom_level[idx] = 1.0
        self.refresh_canvas(idx)

    def on_drag_start(self, event):
        self.drag_start_x = event.x
        self.drag_start_y = event.y

    def on_drag_move(self, event, idx):
        if (idx == 0 and self.src_img_cv is None) or (idx == 1 and self.dst_img_cv is None): return
        dx = event.x - self.drag_start_x
        dy = event.y - self.drag_start_y
        self.offset_x[idx] += dx
        self.offset_y[idx] += dy
        self.drag_start_x = event.x
        self.drag_start_y = event.y
        self.refresh_canvas(idx)

    def on_click(self, event, idx):
        if idx == 0 and self.src_img_cv is None: return
        if idx == 1 and self.dst_img_cv is None: return

        cur_base = self.base_scale[idx]
        cur_zoom = self.zoom_level[idx]
        final_scale = cur_base * cur_zoom

        real_x = int((event.x - self.offset_x[idx]) / final_scale)
        real_y = int((event.y - self.offset_y[idx]) / final_scale)

        img = self.src_img_cv if idx == 0 else self.dst_img_cv
        h, w, _ = img.shape

        if 0 <= real_x < w and 0 <= real_y < h:
            if idx == 0:
                self.src_points.append((real_x, real_y))
                self.history.append('src')
            else:
                self.dst_points.append((real_x, real_y))
                self.history.append('dst')
            self.refresh_canvas(idx)

    def undo_last_point(self):
        if not self.history:
            print("История пуста, нечего отменять.")
            return

        last_action = self.history.pop()

        if last_action == 'src':
            if self.src_points:
                self.src_points.pop()
                self.refresh_canvas(0)
                print("Удалена последняя точка на левом изображении (Source)")
        elif last_action == 'dst':
            if self.dst_points:
                self.dst_points.pop()
                self.refresh_canvas(1)
                print("Удалена последняя точка на правом изображении (Target)")

    def draw_marker(self, canvas, x, y, index):
        r = 5
        color = "#FF00FF"
        canvas.create_oval(x - r, y - r, x + r, y + r, outline=color, width=2)
        canvas.create_text(x + 10, y - 10, text=str(index), fill=color, font=("Arial", 12, "bold"))

    def reset_points(self):
        self.src_points = []
        self.dst_points = []
        self.history = []
        self.zoom_level = [1.0, 1.0]
        self.offset_x = [0, 0]
        self.offset_y = [0, 0]
        if self.src_img_cv is not None: self.refresh_canvas(0)
        if self.dst_img_cv is not None: self.refresh_canvas(1)

    def compute_homography(self):
        if len(self.src_points) < 4 or len(self.dst_points) < 4:
            messagebox.showerror("Ошибка", "Нужно поставить минимум по 4 точки!")
            return

        n_points = min(len(self.src_points), len(self.dst_points))
        pts_src = np.array(self.src_points[:n_points])
        pts_dst = np.array(self.dst_points[:n_points])

        h_matrix, _ = cv2.findHomography(pts_src, pts_dst)

        if h_matrix is None:
            messagebox.showerror("Ошибка", "Не удалось вычислить гомографию.")
            return

        print("-" * 30)
        print("МАТРИЦА ГОМОГРАФИИ (Homography Matrix):")
        print(h_matrix)
        print("-" * 30)
        print("Python list format:")
        print(h_matrix.tolist())
        print("-" * 30)

        height, width, _ = self.dst_img_cv.shape
        warped_img = cv2.warpPerspective(self.src_img_cv, h_matrix, (width, height))

        ResultWindow(self.root, self.dst_img_cv, warped_img)