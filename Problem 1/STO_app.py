#region imports
# Claude helped write this file
import sys
import numpy as np
from scipy.integrate import quad
from PyQt5 import QtWidgets as qtw
from PyQt5 import QtCore as qtc
from PyQt5 import QtGui as qtg
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg
from matplotlib.figure import Figure
#endregion

#region Model
class STOModel():
    """
    Model for the Air Standard Takeoff Distance (STO) calculation.
    Stores all physical parameters and computed results.
    Uses English unit system (gc = 32.174 lbm*ft / (lbf*s^2)).
    """
    def __init__(self):
        """
        Initialize with default parameter values matching the example in the problem.
        """
        # Default parameters
        self.Weight = 56000.0    # Aircraft weight in lbf
        self.Thrust = 13000.0    # Engine thrust in lbf
        self.CLmax  = 2.4        # Max lift coefficient (dimensionless)
        self.CD     = 0.0279     # Drag coefficient (dimensionless)
        self.rho    = 0.002377   # Air density in slug/ft^3
        self.S      = 1000.0     # Wing area in ft^2
        self.gc     = 32.174     # gravitational constant lbm*ft/(lbf*s^2)

        # Results
        self.STO    = 0.0        # Takeoff distance in ft
        self.calculated = False
#endregion

#region Controller
class STOController():
    """
    Controller for the STO problem.  Reads GUI inputs, updates the model,
    and instructs the view to re-draw.
    """
    def __init__(self, model, view):
        """
        :param model: STOModel instance
        :param view:  STOView instance
        """
        self.model = model
        self.view  = view

    # region physics helpers
    def compute_STO(self, weight, thrust):
        """
        Compute takeoff distance for a given weight and thrust using the
        five-equation sequence from the problem statement.

        V_stall = sqrt(Weight / (0.5 * rho * S * CLmax))
        V_TO    = 1.2 * V_stall
        A       = gc * (Thrust / Weight)
        B       = gc / Weight * (0.5 * rho * S * CD)
        S_TO    = integral_0^V_TO  v / (A - B*v^2)  dv

        :param weight: Aircraft weight (lbf)
        :param thrust: Engine thrust (lbf)
        :return: takeoff distance in ft
        """
        m = self.model
        V_stall = np.sqrt(weight / (0.5 * m.rho * m.S * m.CLmax))
        V_TO    = 1.2 * V_stall
        A       = m.gc * (thrust / weight)
        B       = m.gc / weight * (0.5 * m.rho * m.S * m.CD)

        integrand = lambda v: v / (A - B * v**2)
        STO, _ = quad(integrand, 0, V_TO)
        return STO

    def compute_STO_vs_thrust(self, weight, thrust_array):
        """
        Vectorised version of compute_STO over a thrust array.
        :param weight: float
        :param thrust_array: 1-D numpy array
        :return: numpy array of STO values
        """
        return np.array([self.compute_STO(weight, T) for T in thrust_array])
    # endregion

    def calculate(self):
        """
        Called when the user clicks Calculate.
        Reads Weight and Thrust from the view, computes curves and the
        specific operating point, then asks the view to plot.
        """
        try:
            W = float(self.view.le_Weight.text())
            T = float(self.view.le_Thrust.text())
        except ValueError:
            qtw.QMessageBox.warning(None, "Input Error", "Please enter valid numbers for Weight and Thrust.")
            return

        self.model.Weight  = W
        self.model.Thrust  = T
        self.model.STO     = self.compute_STO(W, T)
        self.model.calculated = True

        # Build thrust range for plotting
        thrust_range = np.linspace(max(T * 0.3, 1000), T * 2.5, 300)

        sto_nom  = self.compute_STO_vs_thrust(W,           thrust_range)
        sto_low  = self.compute_STO_vs_thrust(W - 10000.0, thrust_range)
        sto_high = self.compute_STO_vs_thrust(W + 10000.0, thrust_range)

        self.view.plot(thrust_range, sto_nom, sto_low, sto_high,
                       T, self.model.STO, W)
#endregion

#region View
class STOView(qtw.QWidget):
    """
    View for the STO GUI.  Contains line-edits for Weight and Thrust,
    a Calculate button, and an embedded matplotlib canvas.
    """
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Takeoff Distance (STO) Calculator")
        self._build_ui()

    def _build_ui(self):
        """Build all UI widgets and layouts."""
        main_layout = qtw.QVBoxLayout(self)

        # -- Input group box --
        gb = qtw.QGroupBox("Aircraft Parameters")
        form = qtw.QFormLayout(gb)

        self.le_Weight = qtw.QLineEdit("56000")
        self.le_Thrust = qtw.QLineEdit("13000")
        form.addRow("Weight (lbf):", self.le_Weight)
        form.addRow("Thrust (lbf):", self.le_Thrust)

        self.btn_calc = qtw.QPushButton("Calculate")
        form.addRow(self.btn_calc)
        main_layout.addWidget(gb)

        # -- Matplotlib canvas --
        self.figure = Figure(tight_layout=True)
        self.canvas = FigureCanvasQTAgg(self.figure)
        self.ax     = self.figure.add_subplot(111)
        main_layout.addWidget(self.canvas)

    def plot(self, thrust_range, sto_nom, sto_low, sto_high, T_spec, STO_spec, W):
        """
        Draw the three STO curves and place a circle at the specified operating point.

        :param thrust_range: x-axis array of thrust values
        :param sto_nom:      STO for specified weight
        :param sto_low:      STO for weight - 10000 lb
        :param sto_high:     STO for weight + 10000 lb
        :param T_spec:       specified thrust value
        :param STO_spec:     STO at specified thrust and weight
        :param W:            specified weight (for labels)
        """
        ax = self.ax
        ax.clear()

        ax.plot(thrust_range, sto_nom,  'r-',  label=f'W = {W:.0f} lb')
        ax.plot(thrust_range, sto_low,  'b--', label=f'W = {W-10000:.0f} lb')
        ax.plot(thrust_range, sto_high, 'g--', label=f'W = {W+10000:.0f} lb')

        # circle at the operating point
        ax.plot(T_spec, STO_spec, 'ko', markersize=10, markerfacecolor='white',
                label=f'STO = {STO_spec:.0f} ft @ T={T_spec:.0f} lb')

        ax.set_xlabel("Thrust (lbf)", fontsize=12)
        ax.set_ylabel("STO (ft)",     fontsize=12)
        ax.set_title("Takeoff Distance vs Engine Thrust", fontsize=14)
        ax.legend(fontsize=10)
        ax.tick_params(axis='both', which='both', direction='in', top=True, right=True)
        ax.grid(True, alpha=0.3)

        self.canvas.draw()
#endregion

#region App
class MainWindow(qtw.QWidget):
    """
    Main application window that wires up the MVC components.
    """
    def __init__(self):
        super().__init__()
        self.model = STOModel()
        self.view  = STOView()

        # embed the view inside this window
        layout = qtw.QVBoxLayout(self)
        layout.addWidget(self.view)
        self.setWindowTitle("STO Calculator – MAE 3403 Exam 3")

        self.controller = STOController(self.model, self.view)
        self.view.btn_calc.clicked.connect(self.controller.calculate)

        self.show()
#endregion

if __name__ == '__main__':
    app = qtw.QApplication(sys.argv)
    mw  = MainWindow()
    sys.exit(app.exec())
