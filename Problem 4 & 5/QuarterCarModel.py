#region imports
# Claude helped write this file
from scipy.integrate import odeint
from scipy.optimize import minimize
import matplotlib.pyplot as plt
import numpy as np
import math
from PyQt5 import QtWidgets as qtw
from PyQt5 import QtCore as qtc
from PyQt5 import QtGui as qtg

from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg
from matplotlib.figure import Figure
#endregion

#region specialized graphic items
class MassBlock(qtw.QGraphicsItem):
    def __init__(self, CenterX, CenterY, width=30, height=10, parent=None,
                 pen=None, brush=None, name='CarBody', mass=10):
        super().__init__(parent)
        self.x = CenterX; self.y = CenterY
        self.pen = pen; self.brush = brush
        self.width = width; self.height = height
        self.top = self.y - self.height / 2
        self.left = self.x - self.width / 2
        self.rect = qtc.QRectF(self.left, self.top, self.width, self.height)
        self.name = name; self.mass = mass
        self.transformation = qtg.QTransform()
        self.setToolTip(self.name + "\nx={:0.3f}, y={:0.3f}\nmass = {:0.3f}".format(self.x, self.y, self.mass))

    def boundingRect(self):
        return self.transformation.mapRect(self.rect)

    def paint(self, painter, option, widget=None):
        self.transformation.reset()
        if self.pen is not None:   painter.setPen(self.pen)
        if self.brush is not None: painter.setBrush(self.brush)
        self.top = -self.height / 2; self.left = -self.width / 2
        self.rect = qtc.QRectF(self.left, self.top, self.width, self.height)
        painter.drawRect(self.rect)
        self.transformation.translate(self.x, self.y)
        self.setTransform(self.transformation)
        self.transformation.reset()


class Wheel(qtw.QGraphicsItem):
    def __init__(self, CenterX, CenterY, radius=10, parent=None, pen=None,
                 wheelBrush=None, massBrush=None, name='Wheel', mass=10):
        super().__init__(parent)
        self.x = CenterX; self.y = CenterY
        self.pen = pen; self.brush = wheelBrush
        self.radius = radius
        self.rect = qtc.QRectF(self.x - radius, self.y - radius, radius * 2, radius * 2)
        self.name = name; self.mass = mass
        self.transformation = qtg.QTransform()
        self.setToolTip(self.name + "\nx={:0.3f}, y={:0.3f}\nmass = {:0.3f}".format(self.x, self.y, self.mass))
        self.massBlock = MassBlock(CenterX, CenterY, width=2*radius*0.85, height=radius/3,
                                   pen=pen, brush=massBrush, name="Wheel Mass", mass=mass)

    def boundingRect(self):
        return self.transformation.mapRect(self.rect)

    def addToScene(self, scene):
        scene.addItem(self); scene.addItem(self.massBlock)

    def paint(self, painter, option, widget=None):
        self.transformation.reset()
        if self.pen is not None:   painter.setPen(self.pen)
        if self.brush is not None: painter.setBrush(self.brush)
        self.rect = qtc.QRectF(-self.radius, -self.radius, self.radius * 2, self.radius * 2)
        painter.drawEllipse(self.rect)
        self.transformation.translate(self.x, self.y)
        self.setTransform(self.transformation)
        self.transformation.reset()
#endregion

#region MVC
class CarModel():
    """
    Quarter car model data.
    Stores physical parameters, ODE results, and optimisation bounds.
    """
    def __init__(self):
        """
        Default car parameters matching the problem description.
        Mass of 0.25 * mcar = 450 kg.
        """
        self.results   = None
        self.tmax      = 3.0
        self.t         = np.linspace(0, self.tmax, 2000)
        self.tramp     = 1.0
        self.angrad    = 0.1
        self.ymag      = 6.0 / (12 * 3.3)   # 6 inches converted to metres
        self.yangdeg   = 45.0

        # physical parameters (SI)
        self.m1 = 450.0    # car body mass [kg]
        self.m2 = 20.0     # wheel + axle mass [kg]
        self.c1 = 4500.0   # suspension damping [N·s/m]
        self.k1 = 15000.0  # suspension spring [N/m]
        self.k2 = 90000.0  # tyre spring [N/m]
        self.v  = 30.0     # car speed [kph]

        # spring bounds derived from static compression requirements
        # suspension:  static compression 3"–6"  =>  k_min = W/x_max,  k_max = W/x_min
        g   = 9.81
        W1  = self.m1 * g   # weight on suspension spring
        x_susp_min = 3.0 * 0.0254   # 3 inches in metres
        x_susp_max = 6.0 * 0.0254   # 6 inches in metres
        self.mink1 = W1 / x_susp_max   # softest spring
        self.maxk1 = W1 / x_susp_min   # stiffest spring

        # tyre:  static compression 0.75"–1.5"
        W2       = (self.m1 + self.m2) * g
        x_t_min  = 0.75 * 0.0254
        x_t_max  = 1.5  * 0.0254
        self.mink2 = W2 / x_t_max
        self.maxk2 = W2 / x_t_min

        self.accel    = None
        self.accelMax = 0.0
        self.accelLim = 2.0   # 2 g limit

        # stored time data for the plotter
        self.timeData  = None
        self.accelData = None

        self.SSE = 0.0


class CarView():
    """
    View for the quarter car model.
    Builds a matplotlib figure with two tabs: position vs time and force vs time.
    """
    def __init__(self, args):
        """
        :param args: tuple (input_widgets, display_widgets)
        """
        self.input_widgets, self.display_widgets = args
        (self.le_m1, self.le_v, self.le_k1, self.le_c1, self.le_m2, self.le_k2,
         self.le_ang, self.le_tmax, self.chk_IncludeAccel) = self.input_widgets

        (self.gv_Schematic, self.chk_LogX, self.chk_LogY, self.chk_LogAccel,
         self.chk_ShowAccel, self.lbl_MaxMinInfo, self.layout_horizontal_main) = self.display_widgets

        # Build a tab widget to hold position and force plots (Problem 5)
        self.tab_widget = qtw.QTabWidget()

        # -- Tab 1: Position vs time --
        self.position_widget = qtw.QWidget()
        pos_layout = qtw.QVBoxLayout(self.position_widget)
        self.figure_pos  = Figure(tight_layout=True, frameon=True, facecolor='none')
        self.canvas_pos  = FigureCanvasQTAgg(self.figure_pos)
        self.ax          = self.figure_pos.add_subplot()
        self.ax1         = self.ax.twinx()
        pos_layout.addWidget(self.canvas_pos)
        self.tab_widget.addTab(self.position_widget, "Position vs. time")

        # -- Tab 2: Force vs time --
        self.force_widget = qtw.QWidget()
        frc_layout = qtw.QVBoxLayout(self.force_widget)
        self.figure_frc  = Figure(tight_layout=True, frameon=True, facecolor='none')
        self.canvas_frc  = FigureCanvasQTAgg(self.figure_frc)
        self.ax_frc      = self.figure_frc.add_subplot()
        frc_layout.addWidget(self.canvas_frc)
        self.tab_widget.addTab(self.force_widget, "Force vs. time")

        self.layout_horizontal_main.addWidget(self.tab_widget)

        self.buildScene()

    # region scene
    def buildScene(self):
        """Build the schematic graphics scene."""
        self.scene = qtw.QGraphicsScene()
        self.scene.setObjectName("MyScene")
        self.scene.setSceneRect(-200, -200, 400, 400)
        self.gv_Schematic.setScene(self.scene)
        self.setupPensAndBrushes()
        self.Wheel   = Wheel(0, 50, 50, pen=self.penWheel, wheelBrush=self.brushWheel,
                             massBrush=self.brushMass, name="Wheel")
        self.CarBody = MassBlock(0, -70, 100, 30, pen=self.penWheel, brush=self.brushMass,
                                 name="Car Body", mass=150)
        self.Wheel.addToScene(self.scene)
        self.scene.addItem(self.CarBody)

    def setupPensAndBrushes(self):
        self.penWheel   = qtg.QPen(qtg.QColor("orange"))
        self.penWheel.setWidth(1)
        self.brushWheel = qtg.QBrush(qtg.QColor.fromHsv(35, 255, 255, 64))
        self.brushMass  = qtg.QBrush(qtg.QColor(200, 200, 200, 128))
    # endregion

    def updateView(self, model=None):
        """Refresh all GUI output widgets from the model."""
        self.le_m1.setText("{:0.2f}".format(model.m1))
        self.le_k1.setText("{:0.2f}".format(model.k1))
        self.le_c1.setText("{:0.2f}".format(model.c1))
        self.le_m2.setText("{:0.2f}".format(model.m2))
        self.le_k2.setText("{:0.2f}".format(model.k2))
        self.le_ang.setText("{:0.2f}".format(model.yangdeg))
        self.le_tmax.setText("{:0.2f}".format(model.tmax))
        stTmp  = "k1_min = {:0.2f}, k1_max = {:0.2f}\n".format(model.mink1, model.maxk1)
        stTmp += "k2_min = {:0.2f}, k2_max = {:0.2f}\n".format(model.mink2, model.maxk2)
        stTmp += "SSE = {:0.4f}".format(model.SSE)
        self.lbl_MaxMinInfo.setText(stTmp)
        self.doPlot(model)

    def doPlot(self, model=None):
        """
        Tab 1 – Position vs time.
        Tab 2 – Forces vs time.
        """
        if model is None or model.results is None:
            return

        t      = model.timeData
        ycar   = model.results[:, 0]
        ywheel = model.results[:, 2]

        # -- Position plot --
        ax  = self.ax
        ax1 = self.ax1
        ax.clear(); ax1.clear()

        if self.chk_LogX.isChecked():
            ax.set_xlim(0.001, model.tmax); ax.set_xscale('log')
        else:
            ax.set_xlim(0.0, model.tmax);   ax.set_xscale('linear')
        if self.chk_LogY.isChecked():
            ax.set_ylim(0.0001, max(ycar.max(), ywheel.max()) * 1.05)
            ax.set_yscale('log')
        else:
            ax.set_ylim(0.0, max(ycar.max(), ywheel.max()) * 1.05)
            ax.set_yscale('linear')

        ax.plot(t, ycar,   'b-', label='Body Position')
        ax.plot(t, ywheel, 'r-', label='Wheel Position')

        # road profile line
        yroad = np.where(t < model.tramp, model.ymag * (t / model.tramp), model.ymag)
        ax.plot(t, yroad, 'k--', label='Road Profile', alpha=0.6)
        ax.axvline(x=model.tramp)
        ax.axhline(y=model.ymag)

        if self.chk_ShowAccel.isChecked() and model.accelData is not None:
            ax1.plot(t, model.accelData, 'g-', label="Body Accel (g)")
            ax1.axhline(y=model.accelMax, color='orange')
            ax1.set_yscale('log' if self.chk_LogAccel.isChecked() else 'linear')
            ax1.set_ylabel("Y'' (g)", fontsize='large')

        ax.set_ylabel("Vertical Position (m)", fontsize='large')
        ax.set_xlabel("Time (s)", fontsize='large')
        ax.legend(loc='upper left')
        ax1.tick_params(axis='y', which='both', direction='in', right=True)
        ax.tick_params(axis='both', which='both', direction='in', top=True)
        self.canvas_pos.draw()

        # -- Force plot --
        self.ax_frc.clear()
        x1    = ycar
        x2    = ywheel
        x1dot = model.results[:, 1]
        x2dot = model.results[:, 3]

        F_suspension_spring  =  model.k1 * (x2 - x1)
        F_suspension_damper  =  model.c1 * (x2dot - x1dot)
        F_tyre               =  model.k2 * (yroad - x2)

        self.ax_frc.plot(t, F_suspension_spring, 'b-', label='Suspension Spring')
        self.ax_frc.plot(t, F_suspension_damper, 'r-', label='Suspension Damper')
        self.ax_frc.plot(t, F_tyre,              'g-', label='Tyre Spring')
        self.ax_frc.set_xlabel("Time (s)", fontsize='large')
        self.ax_frc.set_ylabel("Force (N)", fontsize='large')
        self.ax_frc.set_title("Spring and Damper Forces vs. Time")
        self.ax_frc.legend()
        self.ax_frc.tick_params(axis='both', which='both', direction='in', top=True, right=True)
        self.canvas_frc.draw()


class CarController():
    """
    Controller for the quarter car model.  Implements MVC pattern.
    """
    def __init__(self, args):
        """
        :param args: tuple (input_widgets, display_widgets) from the app
        """
        self.input_widgets, self.display_widgets = args
        (self.le_m1, self.le_v, self.le_k1, self.le_c1, self.le_m2, self.le_k2,
         self.le_ang, self.le_tmax, self.chk_IncludeAccel) = self.input_widgets

        (self.gv_Schematic, self.chk_LogX, self.chk_LogY, self.chk_LogAccel,
         self.chk_ShowAccel, self.lbl_MaxMinInfo, self.layout_horizontal_main) = self.display_widgets

        self.model = CarModel()
        self.view  = CarView(args)

        # keep a local reference for the accel checkbox (may be overridden by setWidgets)
        self.chk_IncludeAccel = qtw.QCheckBox()

    # region ODE system
    def ode_system(self, X, t):
        """
        Equations of motion for the two-DOF quarter car model.
        State vector: [x1, x1dot, x2, x2dot]
        x1 = car body vertical displacement
        x2 = wheel vertical displacement
        y  = road surface height (forcing function)
        """
        if t < self.model.tramp:
            y = self.model.ymag * (t / self.model.tramp)
        else:
            y = self.model.ymag

        x1    = X[0]
        x1dot = X[1]
        x2    = X[2]
        x2dot = X[3]

        # equation of motion for car body (mass m1)
        x1ddot = (self.model.k1 * (x2 - x1) + self.model.c1 * (x2dot - x1dot)) / self.model.m1
        # equation of motion for wheel (mass m2)
        x2ddot = (self.model.k2 * (y - x2) - self.model.k1 * (x2 - x1) - self.model.c1 * (x2dot - x1dot)) / self.model.m2

        return [x1dot, x1ddot, x2dot, x2ddot]
    # endregion

    # region calculate
    def calculate(self, doCalc=True):
        """
        Read GUI inputs, update model parameters, (re)calculate and refresh view.
        :param doCalc: if True, run the ODE solver
        """
        self.model.m1 = float(self.le_m1.text())
        self.model.m2 = float(self.le_m2.text())
        self.model.c1 = float(self.le_c1.text())
        self.model.k1 = float(self.le_k1.text())
        self.model.k2 = float(self.le_k2.text())
        self.model.v  = float(self.le_v.text())

        # recalculate spring bounds based on current masses
        g = 9.81
        W1 = self.model.m1 * g
        self.model.mink1 = W1 / (6.0 * 0.0254)
        self.model.maxk1 = W1 / (3.0 * 0.0254)
        W2 = (self.model.m1 + self.model.m2) * g
        self.model.mink2 = W2 / (1.5 * 0.0254)
        self.model.maxk2 = W2 / (0.75 * 0.0254)

        self.model.ymag    = 6.0 / (12.0 * 3.3)
        self.model.yangdeg = float(self.le_ang.text())
        self.model.tmax    = float(self.le_tmax.text())

        if doCalc:
            self.doCalc()
        self.SSE((self.model.k1, self.model.c1, self.model.k2), optimizing=False)
        self.view.updateView(self.model)

    def doCalc(self, doPlot=True, doAccel=True):
        """Solve the ODE system and optionally plot."""
        v = 1000.0 * self.model.v / 3600.0  # kph -> m/s
        self.model.angrad = self.model.yangdeg * math.pi / 180.0
        self.model.tramp  = self.model.ymag / (math.sin(self.model.angrad) * v)

        self.model.t       = np.linspace(0, self.model.tmax, 2000)
        self.model.timeData = self.model.t
        ic                  = [0, 0, 0, 0]
        self.model.results  = odeint(self.ode_system, ic, self.model.t)

        if doAccel:
            self.calcAccel()
        if doPlot:
            self.doPlot()

    def calcAccel(self):
        """Calculate vertical acceleration of the car body using finite differences."""
        N   = len(self.model.t)
        vel = self.model.results[:, 1]
        accel = np.zeros(N)
        for i in range(N):
            if i == N - 1:
                h = self.model.t[i] - self.model.t[i - 1]
                accel[i] = (vel[i] - vel[i - 1]) / (9.81 * h)
            else:
                h = self.model.t[i + 1] - self.model.t[i]
                accel[i] = (vel[i + 1] - vel[i]) / (9.81 * h)
        self.model.accel    = accel
        self.model.accelData = accel
        self.model.accelMax  = accel.max()
    # endregion

    # region optimisation
    def OptimizeSuspension(self):
        """
        Use Nelder-Mead to find k1, c1, k2 that minimise the SSE between
        the car body position and the road profile, subject to acceleration limit.
        """
        self.calculate(doCalc=False)  # read GUI but don't solve yet

        # initial guess: middle of each allowable range
        k1_0 = (self.model.mink1 + self.model.maxk1) / 2.0
        k2_0 = (self.model.mink2 + self.model.maxk2) / 2.0
        c1_0 = self.model.c1
        x0   = np.array([k1_0, c1_0, k2_0])

        answer = minimize(self.SSE, x0, method='Nelder-Mead',
                          options={'xatol': 1.0, 'fatol': 0.01, 'maxiter': 5000})

        # write best values back to model
        self.model.k1 = answer.x[0]
        self.model.c1 = answer.x[1]
        self.model.k2 = answer.x[2]
        self.doCalc()
        self.view.updateView(self.model)

    def SSE(self, vals, optimizing=True):
        """
        Objective function: sum of squared errors between car body and road profile.
        Also penalises spring constant violations and excessive acceleration.

        :param vals: (k1, c1, k2) array
        :param optimizing: True when called by the optimiser (enables penalties)
        :return: SSE scalar
        """
        k1, c1, k2 = vals
        self.model.k1 = k1
        self.model.c1 = c1
        self.model.k2 = k2
        self.doCalc(doPlot=False)

        SSE = 0.0
        for i, t in enumerate(self.model.t):
            y      = self.model.results[i, 0]
            ytarget = self.model.ymag * (t / self.model.tramp) if t < self.model.tramp else self.model.ymag
            SSE   += (y - ytarget) ** 2

        if optimizing:
            if k1 < self.model.mink1 or k1 > self.model.maxk1:
                SSE += 100
            if c1 < 10:
                SSE += 100
            if k2 < self.model.mink2 or k2 > self.model.maxk2:
                SSE += 100
            if self.model.accelMax > self.model.accelLim and self.chk_IncludeAccel.isChecked():
                SSE += (self.model.accelMax - self.model.accelLim) ** 2

        self.model.SSE = SSE
        return SSE
    # endregion

    def setWidgets(self, w):
        """Pass widgets through to the view."""
        self.view.setWidgets(w) if hasattr(self.view, 'setWidgets') else None
        self.chk_IncludeAccel = self.view.chk_IncludeAccel

    def doPlot(self):
        self.view.doPlot(self.model)
#endregion

def main():
    """Standalone test entry point (no GUI)."""
    pass

if __name__ == '__main__':
    main()
