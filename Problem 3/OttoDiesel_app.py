#region imports
# Claude helped write this file
from OttoDiesel_GUI import Ui_Form
from PyQt5 import uic
import sys
from PyQt5 import QtWidgets as qtw
from Otto import ottoCycleController
from Diesel import dieselCycleController
from Dual import dualCycleController
from Air import *

from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg
from matplotlib.figure import Figure
#endregion

class MainWindow(qtw.QWidget, Ui_Form):
    def __init__(self):
        """
        Main window constructor.  Wires up Otto, Diesel, and Dual cycle controllers
        and connects all signals/slots for the GUI.
        """
        super().__init__()
        self.setupUi(self)
        self.calculated = False

        self.figure = Figure(figsize=(8, 8), tight_layout=True, frameon=True, facecolor='none')
        self.canvas = FigureCanvasQTAgg(self.figure)
        self.ax = self.figure.add_subplot()
        self.main_VerticalLayout.addWidget(self.canvas)

        self.rdo_Metric.toggled.connect(self.setUnits)
        self.btn_Calculate.clicked.connect(self.calcCycle)
        self.cmb_Abcissa.currentIndexChanged.connect(self.doPlot)
        self.cmb_Ordinate.currentIndexChanged.connect(self.doPlot)
        self.chk_LogAbcissa.stateChanged.connect(self.doPlot)
        self.chk_LogOrdinate.stateChanged.connect(self.doPlot)
        self.cmb_OttoDiesel.currentIndexChanged.connect(self.selectCycle)

        if self.cmb_OttoDiesel.count() < 3:
            self.cmb_OttoDiesel.addItem("Dual")

        self.otto   = ottoCycleController()
        self.diesel = dieselCycleController()
        self.dual   = dualCycleController()
        self.controller = self.otto

        self.someWidgets = []
        self.someWidgets += [self.lbl_THigh, self.lbl_TLow, self.lbl_P0, self.lbl_V0, self.lbl_CR]
        self.someWidgets += [self.le_THigh,  self.le_TLow,  self.le_P0,  self.le_V0,  self.le_CR]
        self.someWidgets += [self.le_T1, self.le_T2, self.le_T3, self.le_T4]
        self.someWidgets += [self.lbl_T1Units, self.lbl_T2Units, self.lbl_T3Units, self.lbl_T4Units]
        self.someWidgets += [self.le_PowerStroke, self.le_CompressionStroke, self.le_HeatAdded, self.le_Efficiency]
        self.someWidgets += [self.lbl_PowerStrokeUnits, self.lbl_CompressionStrokeUnits, self.lbl_HeatInUnits]
        self.someWidgets += [self.rdo_Metric, self.cmb_Abcissa, self.cmb_Ordinate]
        self.someWidgets += [self.chk_LogAbcissa, self.chk_LogOrdinate, self.ax, self.canvas]

        self.otto.setWidgets(w=self.someWidgets)
        self.diesel.setWidgets(w=self.someWidgets)
        self.dual.setWidgets(w=self.someWidgets)

        self.show()

    def clamp(self, val, low, high):
        if self.isfloat(val):
            val = float(val)
            if val > high: return float(high)
            if val < low:  return float(low)
            return val
        return float(low)

    def isfloat(self, value):
        if value == 'NaN': return False
        try:
            float(value)
            return True
        except ValueError:
            return False

    def doPlot(self):
        self.controller.updateView()

    def selectCycle(self):
        """
        Switch between Otto (0), Diesel (1), Dual (2).
        Resets fields to safe defaults before updating the view.
        """
        idx = self.cmb_OttoDiesel.currentIndex()
        if idx == 0:
            cycle_name = 'Otto'
            self.controller = self.otto
            self.le_THigh.setText('3600.00')
            self.le_TLow.setText('500.00')
            self.le_P0.setText('1.00')
            self.le_V0.setText('0.0200')
            self.le_CR.setText('8.0')
            self.rdo_English.setChecked(True)
        elif idx == 1:
            cycle_name = 'Diesel'
            self.controller = self.diesel
            self.le_THigh.setText('2.0')
            self.le_TLow.setText('500.00')
            self.le_P0.setText('1.00')
            self.le_V0.setText('0.0200')
            self.le_CR.setText('18.0')
            self.rdo_English.setChecked(True)
        else:
            cycle_name = 'Dual'
            self.controller = self.dual
            self.le_THigh.setText('1.5')
            self.le_TLow.setText('300.00')
            self.le_P0.setText('100000.00')
            self.le_V0.setText('1.2')
            self.le_CR.setText('18.0')
            self.rdo_Metric.setChecked(True)
        self.gb_Input.setTitle('Input for Air Standard {} Cycle:'.format(cycle_name))
        self.controller.updateView()

    def setUnits(self):
        self.controller.updateView()

    def calcCycle(self):
        self.controller.calc()


if __name__ == '__main__':
    app = qtw.QApplication(sys.argv)
    mw = MainWindow()
    mw.setWindowTitle('Otto / Diesel / Dual Cycle Calculator')
    sys.exit(app.exec())
