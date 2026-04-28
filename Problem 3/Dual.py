#region imports
# Claude helped write this file
from Air import *
from matplotlib import pyplot as plt
from PyQt5 import QtWidgets as qtw
import sys
#endregion

#region class definitions
class dualCycleModel():
    """
    Air Standard Dual Cycle Model.
    The dual cycle has FIVE states and consists of five internally reversible processes:
      1. Isentropic compression  State 1 -> State 2  (V1 = r*V2)
      2. Constant-volume heat addition  State 2 -> State 3  until P3 = alpha*P2
      3. Constant-pressure heat addition  State 3 -> State 4  (V4 = rc*V3)
      4. Isentropic expansion  State 4 -> State 5  (V5 = V1)
      5. Constant-volume heat rejection  State 5 -> State 1

    :param p_initial:  Initial pressure (Pa)
    :param v_cylinder: Cylinder volume (m^3)
    :param t_initial:  Initial temperature (K)
    :param alpha:      Pressure ratio  P3/P2  (constant-volume heat addition)
    :param cutoff:     Cutoff ratio    V4/V3  (constant-pressure heat addition)
    :param ratio:      Compression ratio  V1/V2
    """
    def __init__(self, p_initial=1e5, v_cylinder=3e-3, t_initial=300,
                 alpha=1.5, cutoff=1.2, ratio=18.0,
                 name='Air Standard Dual Cycle'):
        self.units = units()
        self.units.SI = True
        self.air = air()
        self.air.set(P=p_initial, T=t_initial)
        self.p_initial  = p_initial
        self.T_initial  = t_initial
        self.Ratio      = ratio
        self.Alpha      = alpha     # pressure ratio  P3/P2
        self.Cutoff     = cutoff    # cutoff ratio    V4/V3
        self.V_Cylinder = v_cylinder

        self.air.n = self.V_Cylinder / self.air.State.v
        self.air.m = self.air.n * self.air.MW

        # calculate the five states
        self.State1 = self.air.set(P=self.p_initial,                T=self.T_initial)
        self.State2 = self.air.set(v=self.State1.v / self.Ratio,    s=self.State1.s)
        self.State3 = self.air.set(P=self.State2.P * self.Alpha,    v=self.State2.v)
        self.State4 = self.air.set(P=self.State3.P,                 v=self.State3.v * self.Cutoff)
        self.State5 = self.air.set(v=self.State1.v,                 s=self.State4.s)

        self.W_Compression = self.State2.u - self.State1.u
        self.W_Power       = (self.State4.u - self.State5.u) + self.State3.P * (self.State4.v - self.State3.v)
        self.Q_In          = (self.State3.u - self.State2.u) + (self.State4.h - self.State3.h)
        self.Q_Out         = self.State5.u - self.State1.u

        self.W_Cycle = self.W_Power - self.W_Compression
        self.Eff     = 100.0 * self.W_Cycle / self.Q_In if self.Q_In != 0 else 0.0

        self.upperCurve = StateDataForPlotting()
        self.lowerCurve = StateDataForPlotting()
        self.calculated = False
        self.cycleType  = 'dual'

    def getSI(self):
        return self.units.SI


class dualCycleController():
    """
    Controller for the dual cycle following the MVC pattern used by Otto and Diesel.
    """
    def __init__(self, model=None, ax=None):
        self.model = dualCycleModel() if model is None else model
        self.view  = dualCycleView()
        self.view.ax = ax

    # region model operations
    def calc(self):
        """
        Read values from the GUI widgets and run the dual cycle calculation.
        Widget reuse for Dual cycle:
          le_THigh -> alpha  (pressure ratio P3/P2)
          le_TLow  -> T_0   (initial temperature)
          le_P0    -> P_0   (initial pressure)
          le_V0    -> cutoff ratio rc  (V4/V3)
          le_CR    -> compression ratio r
        """
        T0     = float(self.view.le_TLow.text())
        P0     = float(self.view.le_P0.text())
        cutoff = float(self.view.le_V0.text())   # le_V0 repurposed as cutoff ratio
        alpha  = float(self.view.le_THigh.text()) # le_THigh repurposed for alpha
        CR     = float(self.view.le_CR.text())
        metric = self.view.rdo_Metric.isChecked()
        self.set(T_0=T0, P_0=P0, V_0=3e-3, alpha=alpha, cutoff=cutoff, ratio=CR, SI=metric)

    def set(self, T_0=300.0, P_0=1e5, V_0=3e-3, alpha=1.5, cutoff=1.2, ratio=18.0, SI=True):
        """
        Set the cycle parameters and calculate all states.
        :param T_0:    Initial temperature (K or R)
        :param P_0:    Initial pressure (Pa or atm)
        :param V_0:    Cylinder volume (m^3 or ft^3)
        :param alpha:  Pressure ratio P3/P2
        :param cutoff: Cutoff ratio V4/V3
        :param ratio:  Compression ratio V1/V2
        :param SI:     True for metric, False for English
        """
        self.model.units.set(SI=SI)
        self.model.T_initial  = T_0  if SI else T_0  / self.model.units.CF_T
        self.model.p_initial  = P_0  if SI else P_0  / self.model.units.CF_P
        self.model.V_Cylinder = V_0  if SI else V_0  / self.model.units.CF_V
        self.model.Ratio      = ratio
        self.model.Alpha      = alpha
        self.model.Cutoff     = cutoff

        m = self.model
        m.State1 = m.air.set(P=m.p_initial,             T=m.T_initial,          name='State 1 - BDC')
        m.State2 = m.air.set(v=m.State1.v / m.Ratio,    s=m.State1.s,           name='State 2 - TDC')
        m.State3 = m.air.set(P=m.State2.P * m.Alpha,    v=m.State2.v,           name='State 3 - TDC (CV end)')
        m.State4 = m.air.set(P=m.State3.P,              v=m.State3.v * m.Cutoff,name='State 4 - (CP end)')
        m.State5 = m.air.set(v=m.State1.v,              s=m.State4.s,           name='State 5 - BDC')

        m.air.n = m.V_Cylinder / m.air.State.v
        m.air.m = m.air.n * m.air.MW

        m.W_Compression = m.State2.u - m.State1.u
        m.W_Power       = (m.State4.u - m.State5.u) + m.State3.P * (m.State4.v - m.State3.v)
        m.Q_In          = (m.State3.u - m.State2.u) + (m.State4.h - m.State3.h)
        m.Q_Out         = m.State5.u - m.State1.u
        m.W_Cycle       = m.W_Power - m.W_Compression
        m.Eff           = 100.0 * m.W_Cycle / m.Q_In if m.Q_In != 0 else 0.0
        m.calculated    = True

        self.buildDataForPlotting()
        self.updateView()

    def buildDataForPlotting(self):
        """
        Build upper and lower curve data for the T-s (or other) diagram.
        Upper curve: 2->3 (CV), 3->4 (CP), 4->5 (isentropic), 5->1 (CV rejection)
        Lower curve: 1->2 (isentropic compression)
        """
        self.model.upperCurve.clear()
        self.model.lowerCurve.clear()
        a = air()
        m = self.model

        # 2->3  constant volume heat addition
        for T in np.linspace(m.State2.T, m.State3.T, 20):
            st = a.set(T=T, v=m.State2.v)
            self.model.upperCurve.add((st.T, st.P, st.u, st.h, st.s, st.v))

        # 3->4  constant pressure heat addition
        for T in np.linspace(m.State3.T, m.State4.T, 20):
            st = a.set(T=T, P=m.State3.P)
            self.model.upperCurve.add((st.T, st.P, st.u, st.h, st.s, st.v))

        # 4->5  isentropic expansion
        for v in np.linspace(m.State4.v, m.State5.v, 20):
            st = a.set(v=v, s=m.State4.s)
            self.model.upperCurve.add((st.T, st.P, st.u, st.h, st.s, st.v))

        # 5->1  constant volume heat rejection
        for T in np.linspace(m.State5.T, m.State1.T, 20):
            st = a.set(T=T, v=m.State5.v)
            self.model.upperCurve.add((st.T, st.P, st.u, st.h, st.s, st.v))

        # 1->2  isentropic compression
        for v in np.linspace(m.State1.v, m.State2.v, 20):
            st = a.set(v=v, s=m.State1.s)
            self.model.lowerCurve.add((st.T, st.P, st.u, st.h, st.s, st.v))

    # endregion

    # region view interface
    def setWidgets(self, w=None):
        """Pass GUI widgets to the view (same signature as otto/diesel controllers)."""
        [self.view.lbl_THigh, self.view.lbl_TLow, self.view.lbl_P0, self.view.lbl_V0, self.view.lbl_CR,
         self.view.le_THigh,  self.view.le_TLow,  self.view.le_P0,  self.view.le_V0,  self.view.le_CR,
         self.view.le_T1,     self.view.le_T2,    self.view.le_T3,  self.view.le_T4,
         self.view.lbl_T1Units, self.view.lbl_T2Units, self.view.lbl_T3Units, self.view.lbl_T4Units,
         self.view.le_PowerStroke, self.view.le_CompressionStroke, self.view.le_HeatAdded, self.view.le_Efficiency,
         self.view.lbl_PowerStrokeUnits, self.view.lbl_CompressionStrokeUnits, self.view.lbl_HeatInUnits,
         self.view.rdo_Metric, self.view.cmb_Abcissa, self.view.cmb_Ordinate,
         self.view.chk_LogAbcissa, self.view.chk_LogOrdinate, self.view.ax, self.view.canvas] = w

    def updateView(self):
        self.view.updateView(cycle=self.model)

    def plot_cycle_XY(self, X='s', Y='T', logx=False, logy=False, mass=False, total=False):
        self.view.plot_cycle_XY(self.model, X=X, Y=Y, logx=logx, logy=logy, mass=mass, total=total)
    # endregion


class dualCycleView():
    """
    View class for the dual cycle.  Mirrors the structure of ottoCycleView and dieselCycleView.
    """
    def __init__(self):
        # placeholder widgets – replaced by setWidgets when GUI is available
        self.lbl_THigh = qtw.QLabel()
        self.lbl_TLow  = qtw.QLabel()
        self.lbl_P0    = qtw.QLabel()
        self.lbl_V0    = qtw.QLabel()
        self.lbl_CR    = qtw.QLabel()
        self.le_THigh  = qtw.QLineEdit()
        self.le_TLow   = qtw.QLineEdit()
        self.le_P0     = qtw.QLineEdit()
        self.le_V0     = qtw.QLineEdit()
        self.le_CR     = qtw.QLineEdit()
        self.le_Cutoff = qtw.QLineEdit()  # extra widget for cutoff ratio
        self.le_T1     = qtw.QLineEdit()
        self.le_T2     = qtw.QLineEdit()
        self.le_T3     = qtw.QLineEdit()
        self.le_T4     = qtw.QLineEdit()
        self.lbl_T1Units = qtw.QLabel()
        self.lbl_T2Units = qtw.QLabel()
        self.lbl_T3Units = qtw.QLabel()
        self.lbl_T4Units = qtw.QLabel()
        self.le_Efficiency         = qtw.QLineEdit()
        self.le_PowerStroke        = qtw.QLineEdit()
        self.le_CompressionStroke  = qtw.QLineEdit()
        self.le_HeatAdded          = qtw.QLineEdit()
        self.lbl_PowerStrokeUnits       = qtw.QLabel()
        self.lbl_CompressionStrokeUnits = qtw.QLabel()
        self.lbl_HeatInUnits            = qtw.QLabel()
        self.rdo_Metric    = qtw.QRadioButton()
        self.cmb_Abcissa   = qtw.QComboBox()
        self.cmb_Ordinate  = qtw.QComboBox()
        self.chk_LogAbcissa  = qtw.QCheckBox()
        self.chk_LogOrdinate = qtw.QCheckBox()
        self.canvas = None
        self.ax     = None

    def updateView(self, cycle):
        """Update labels, line edits, and the plot."""
        cycle.units.set(SI=self.rdo_Metric.isChecked())
        logx  = self.chk_LogAbcissa.isChecked()
        logy  = self.chk_LogOrdinate.isChecked()
        xvar  = self.cmb_Abcissa.currentText()
        yvar  = self.cmb_Ordinate.currentText()
        if cycle.calculated:
            self.plot_cycle_XY(cycle, X=xvar, Y=yvar, logx=logx, logy=logy, mass=False, total=True)
        self.updateDisplayWidgets(Model=cycle)

    def convertDataCol(self, cycle, data=None, colName='T', mass=False, total=False):
        """Convert a column of data from SI molar units to display units."""
        UC  = cycle.units
        n   = cycle.air.n
        MW  = cycle.air.MW
        TCF = 1.0 if UC.SI else UC.CF_T
        PCF = 1.0 if UC.SI else UC.CF_P
        hCF = 1.0 if UC.SI else UC.CF_e
        uCF = 1.0 if UC.SI else UC.CF_e
        sCF = 1.0 if UC.SI else UC.CF_s
        vCF = 1.0 if UC.SI else UC.CF_v
        nCF = 1.0 if UC.SI else UC.CF_n
        if mass:
            hCF /= MW; uCF /= MW; sCF /= MW; vCF /= MW
        elif total:
            hCF *= n * nCF; uCF *= n * nCF; sCF *= n * nCF; vCF *= n * nCF
        w = colName.lower()
        if w == 't': return [T * TCF for T in data]
        if w == 'h': return [h * hCF for h in data]
        if w == 'u': return [u * uCF for u in data]
        if w == 's': return [s * sCF for s in data]
        if w == 'v': return [v * vCF for v in data]
        if w == 'p': return [P * PCF for P in data]

    def plot_cycle_XY(self, cycle, X='s', Y='T', logx=False, logy=False, mass=False, total=False):
        """Plot any two thermodynamic properties for the dual cycle."""
        if X == Y:
            return
        QTPlotting = True
        if self.ax is None:
            self.ax = plt.subplot()
            QTPlotting = False

        ax = self.ax
        ax.clear()
        ax.set_xscale('log' if logx else 'linear')
        ax.set_yscale('log' if logy else 'linear')

        XdataLC = self.convertDataCol(cycle, colName=X, data=cycle.lowerCurve.getDataCol(X), mass=mass, total=total)
        YdataLC = self.convertDataCol(cycle, colName=Y, data=cycle.lowerCurve.getDataCol(Y), mass=mass, total=total)
        XdataUC = self.convertDataCol(cycle, colName=X, data=cycle.upperCurve.getDataCol(X), mass=mass, total=total)
        YdataUC = self.convertDataCol(cycle, colName=Y, data=cycle.upperCurve.getDataCol(Y), mass=mass, total=total)

        ax.plot(XdataLC, YdataLC, color='k')
        ax.plot(XdataUC, YdataUC, color='b')

        cycle.units.setPlotUnits(SI=cycle.units.SI, mass=mass, total=total)
        ax.set_ylabel(cycle.lowerCurve.getAxisLabel(Y, Units=cycle.units), fontsize='large')
        ax.set_xlabel(cycle.lowerCurve.getAxisLabel(X, Units=cycle.units), fontsize='large')
        ax.set_title('Dual Cycle', fontsize='large')
        ax.tick_params(axis='both', which='both', direction='in', top=True, right=True, labelsize='large')

        # plot state circles for states 1-5
        for state_orig, label in zip(
                [cycle.State1, cycle.State2, cycle.State3, cycle.State4, cycle.State5],
                ['1','2','3','4','5']):
            st = dc(state_orig)
            st.ConvertStateData(SI=cycle.getSI(), Units=cycle.units, n=cycle.air.n,
                                MW=cycle.air.MW, mass=mass, total=total)
            ax.plot(st.getVal(X), st.getVal(Y), marker='o', markerfacecolor='w', markeredgecolor='k')

        if not QTPlotting:
            plt.show()
        else:
            self.canvas.draw()

    def updateDisplayWidgets(self, Model=None):
        """Fill GUI output widgets from the model data."""
        U  = Model.units
        SI = U.SI

        self.lbl_THigh.setText('Alpha (P3/P2):')
        self.lbl_TLow.setText('T Low ({})'.format(U.TUnits))
        self.lbl_P0.setText('P0 ({})'.format(U.PUnits))
        self.lbl_V0.setText('Cutoff rc (V4/V3):')

        self.lbl_T1Units.setText(U.TUnits)
        self.lbl_T2Units.setText(U.TUnits)
        self.lbl_T3Units.setText(U.TUnits)
        self.lbl_T4Units.setText(U.TUnits)

        if U.changed or Model.calculated:
            if Model.calculated:
                CFE = 1.0 if SI else U.CF_E
                CFP = 1.0 if SI else U.CF_P
                CFV = 1.0 if SI else U.CF_V
                self.le_THigh.setText('{:0.3f}'.format(Model.Alpha))
                self.le_TLow.setText('{:0.2f}'.format(Model.T_initial if SI else U.T_KtoR(Model.T_initial)))
                self.le_P0.setText('{:0.2f}'.format(Model.p_initial * CFP))
                self.le_V0.setText('{:0.3f}'.format(Model.Cutoff))  # show cutoff ratio
                self.le_T1.setText('{:0.2f}'.format(Model.State1.T if SI else U.T_KtoR(Model.State1.T)))
                self.le_T2.setText('{:0.2f}'.format(Model.State2.T if SI else U.T_KtoR(Model.State2.T)))
                self.le_T3.setText('{:0.2f}'.format(Model.State3.T if SI else U.T_KtoR(Model.State3.T)))
                self.le_T4.setText('{:0.2f}'.format(Model.State4.T if SI else U.T_KtoR(Model.State4.T)))
                self.le_Efficiency.setText('{:0.3f}'.format(Model.Eff))
                self.le_PowerStroke.setText('{:0.3f}'.format(Model.air.n * Model.W_Power * CFE))
                self.le_CompressionStroke.setText('{:0.3f}'.format(Model.air.n * Model.W_Compression * CFE))
                self.le_HeatAdded.setText('{:0.3f}'.format(Model.air.n * Model.Q_In * CFE))
                self.lbl_PowerStrokeUnits.setText(U.EUnits)
                self.lbl_CompressionStrokeUnits.setText(U.EUnits)
                self.lbl_HeatInUnits.setText(U.EUnits)
            else:
                CFP = 1 / U.CF_P if SI else U.CF_P
                CFV = 1 / U.CF_V if SI else U.CF_V
                t_initial = float(self.le_TLow.text())
                p_initial = float(self.le_P0.text())
                v_initial = float(self.le_V0.text())
                self.le_THigh.setText('1.5')
                self.le_TLow.setText('{:0.2f}'.format(U.T_RtoK(t_initial) if SI else U.T_KtoR(t_initial)))
                self.le_P0.setText('{:0.2f}'.format(p_initial * CFP))
                self.le_V0.setText('1.2')   # default cutoff ratio
            U.changed = False
#endregion
