import math
import random
import tkinter as tk
from tkinter import ttk
from dataclasses import dataclass

DT = 0.05
MIN_STEPS = 500
MAX_STEPS = 3000
MAX_SPEED = 85.0
MAX_ACCEL = 180.0
RADIUS = 5
NEIGHBOR_RADIUS = 55
LEFT, RIGHT, CY = 35, 755, 210


def limit(x, y, maximum):
    length = math.hypot(x, y)
    if length > maximum:
        return x * maximum / length, y * maximum / length
    return x, y


@dataclass
class Agent:
    id: int
    x: float
    y: float
    vx: float = 0
    vy: float = 0
    exit_time: float = -1
    neighbors: int = 0


class Simulation:
    def __init__(self, count=40, corridor=240, door=55, separation=2.5):
        self.count, self.corridor, self.door = count, corridor, door
        self.separation = separation
        self.top, self.bottom = CY-corridor/2, CY+corridor/2
        self.step = 0
        self.peak_queue = 0
        self.agents = []
        rng = random.Random(42)
        positions = [(x, y) for x in range(55, 300, 14)
                     for y in range(int(self.top)+12, int(self.bottom)-10, 14)]
        rng.shuffle(positions)
        for i, (x, y) in enumerate(positions[:count]):
            self.agents.append(Agent(i+1, x, y, rng.uniform(0, 12), rng.uniform(-5, 5)))
        self.count = len(self.agents)

    @property
    def active(self):
        return [a for a in self.agents if a.exit_time < 0]

    @property
    def done(self):
        return self.step >= MAX_STEPS or (self.step >= MIN_STEPS and not self.active)

    def update(self):
        if self.done:
            return
        self.step += 1
        active = self.active
        self.peak_queue = max(self.peak_queue, sum(a.x > RIGHT-100 for a in active))
        changes = []
        for a in active:
            cx = cy = ax = ay = sx = sy = 0.0
            n = 0
            for b in active:
                if a is b:
                    continue
                dx, dy = b.x-a.x, b.y-a.y
                d2 = dx*dx+dy*dy
                if d2 < NEIGHBOR_RADIUS**2:
                    n += 1
                    cx += b.x; cy += b.y
                    ax += b.vx; ay += b.vy
                    if 0 < d2 < 22**2:
                        d = math.sqrt(d2)
                        force = (22-d)*2.5/d
                        sx -= dx*force; sy -= dy*force
            a.neighbors = n
            if n:
                cx = (cx/n-a.x)*0.6; cy = (cy/n-a.y)*0.6
                ax = (ax/n-a.vx)*0.7; ay = (ay/n-a.vy)*0.7
            # Goal seeking: approach the center of the exit.
            gx, gy = RIGHT+30-a.x, CY-a.y
            length = math.hypot(gx, gy) or 1
            gx = (MAX_SPEED*gx/length-a.vx)*2.4
            gy = (MAX_SPEED*gy/length-a.vy)*2.4
            fx = gx+0.35*cx+0.45*ax+self.separation*sx
            fy = gy+0.35*cy+0.45*ay+self.separation*sy
            fx, fy = limit(fx, fy, MAX_ACCEL)
            vx, vy = limit(a.vx+fx*DT, a.vy+fy*DT, MAX_SPEED)
            changes.append((a, vx, vy))
        for a, vx, vy in changes:
            a.vx, a.vy = vx, vy
            a.x += vx*DT; a.y += vy*DT
            if a.y < self.top+RADIUS or a.y > self.bottom-RADIUS:
                a.y = max(self.top+RADIUS, min(self.bottom-RADIUS, a.y)); a.vy = 0
            if a.x < LEFT+RADIUS:
                a.x = LEFT+RADIUS; a.vx = 0
            inside_door = abs(a.y-CY) <= self.door/2-RADIUS
            if a.x >= RIGHT-RADIUS and not inside_door:
                a.x = RIGHT-RADIUS; a.vx = 0
            elif a.x >= RIGHT+RADIUS:
                a.exit_time = self.step*DT

    def report(self):
        times = [a.exit_time for a in self.agents if a.exit_time >= 0]
        return (f'Агентов: {self.count}; коридор: {self.corridor}; выход: {self.door}; '
                f'разделение: {self.separation}\n'
                f'Шагов: {self.step}; вышли: {len(times)}/{self.count}; '
                f'пик скопления у выхода: {self.peak_queue}\n'
                f'Время выхода группы: {max(times):.2f} с' if len(times)==self.count else
                f'Агентов: {self.count}; коридор: {self.corridor}; выход: {self.door}; '
                f'разделение: {self.separation}\nШагов: {self.step}; вышли: {len(times)}/{self.count}; '
                f'пик скопления у выхода: {self.peak_queue}\nГруппа не вышла полностью')


class App:
    def __init__(self, root):
        self.root = root
        root.title('Лабораторная №3 — Boids: движение пешеходов')
        controls = ttk.Frame(root, padding=8); controls.pack(fill='x')
        self.vars = []
        for label, default, low, high, inc in [
            ('Пешеходы', 40, 20, 80, 10), ('Коридор', 240, 100, 320, 20),
            ('Выход', 55, 20, 90, 5), ('Разделение', 2.5, 0, 8, 0.5)]:
            ttk.Label(controls, text=label).pack(side='left', padx=3)
            v = tk.StringVar(value=str(default)); self.vars.append(v)
            ttk.Spinbox(controls, from_=low, to=high, increment=inc, textvariable=v, width=5).pack(side='left')
        buttons = ttk.Frame(root); buttons.pack(fill='x')
        ttk.Button(buttons, text='Новый запуск', command=self.reset).pack(side='left', padx=5)
        ttk.Button(buttons, text='Пауза / продолжить', command=self.pause).pack(side='left')
        ttk.Button(buttons, text='Эксперименты', command=self.experiments).pack(side='left', padx=5)
        self.canvas = tk.Canvas(root, width=800, height=420, bg='#edf3f7', highlightthickness=0)
        self.canvas.pack()
        self.status = ttk.Label(root, padding=8); self.status.pack(fill='x')
        self.reset(); self.tick()

    def reset(self):
        try:
            n, c, d = [int(float(v.get())) for v in self.vars[:3]]
            s = float(self.vars[3].get())
            if not (20<=n<=80 and 100<=c<=320 and 20<=d<=90 and 0<=s<=8):
                raise ValueError
        except ValueError:
            self.status.config(text='Проверьте параметры в допустимых диапазонах.')
            return
        self.sim = Simulation(n,c,d,s); self.running = True; self.logged = False
        self.draw()

    def pause(self):
        self.running = not self.running

    def draw(self):
        c, s = self.canvas, self.sim
        c.delete('all')
        c.create_rectangle(LEFT,s.top,RIGHT,s.bottom,fill='white',outline='')
        for x1,y1,x2,y2 in [(LEFT,s.top,RIGHT,s.top),(LEFT,s.bottom,RIGHT,s.bottom),
            (LEFT,s.top,LEFT,s.bottom),(RIGHT,s.top,RIGHT,CY-s.door/2),
            (RIGHT,CY+s.door/2,RIGHT,s.bottom)]:
            c.create_line(x1,y1,x2,y2,width=5,fill='#334155')
        c.create_line(RIGHT,CY-s.door/2,RIGHT,CY+s.door/2,width=5,fill='#16a34a')
        c.create_text(775,CY,text='→',fill='#16a34a',font=('Arial',20,'bold'))
        c.create_text(400,24,text='Синий — пешеход  |  Оранжевый — высокая плотность  |  Зелёный — выход',fill='#334155')
        for a in s.active:
            color = '#ea580c' if a.neighbors>=7 else '#2563eb'
            c.create_oval(a.x-RADIUS,a.y-RADIUS,a.x+RADIUS,a.y+RADIUS,fill=color,outline='')
        self.status.config(text=f'Шаг: {s.step} | Время модели: {s.step*DT:.2f} с | Вышли: {s.count-len(s.active)}/{s.count} | Пик скопления: {s.peak_queue}')

    def tick(self):
        if self.running and not self.sim.done:
            self.sim.update(); self.draw()
        if self.sim.done and not self.logged:
            self.logged = True
            print('\n'+self.sim.report())
            for a in self.sim.agents:
                print(f'Пешеход {a.id}: {a.exit_time:.2f} с' if a.exit_time>=0 else f'Пешеход {a.id}: не вышел')
            self.status.config(text=self.sim.report())
        self.root.after(20,self.tick)

    def experiments(self):
        self.running = False
        win = tk.Toplevel(self.root); win.title('Сравнение экспериментов')
        output = tk.Text(win,width=95,height=25,font=('Consolas',11)); output.pack(padx=10,pady=10)
        cases = [('Базовый',40,240,55,2.5),('Высокая плотность',70,240,55,2.5),
                 ('Узкий коридор и выход',40,120,25,2.5),('Усиленное разделение',70,240,55,5.0)]
        def run(i=0):
            if i==len(cases):
                output.insert('end','Эксперименты завершены.\n'); return
            name,*params=cases[i]; sim=Simulation(*params)
            while not sim.done:
                sim.update()
            result=name+'\n'+sim.report()+'\n\n'
            output.insert('end',result); print(result)
            win.after(10,lambda: run(i+1))
        win.after(10,run)


if __name__ == '__main__':
    root = tk.Tk()
    App(root)
    root.mainloop()
