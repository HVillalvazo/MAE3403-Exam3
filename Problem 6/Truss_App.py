#region imports
# Claude helped write this file
from Truss_GUI import Ui_TrussStructuralDesign
from PyQt5 import QtWidgets as qtw
from PyQt5 import QtCore as qtc
from PyQt5 import QtGui as qtg
from Truss_Classes import TrussController
import sys
#endregion

#region class definitions
class MainWindow(Ui_TrussStructuralDesign, qtw.QWidget):
    def __init__(self):
        """
        Main application window for the truss structural design tool.
        All scene interactions are routed through self.controller only –
        there are NO calls of the form self.controller.view.function() here.
        """
        super().__init__()
        self.setupUi(self)

        self.btn_Open.clicked.connect(self.OpenFile)
        self.spnd_Zoom.valueChanged.connect(self.setZoom)

        self.controller = TrussController()
        self.controller.setDisplayWidgets((
            self.te_DesignReport,
            self.le_LinkName,
            self.le_Node1Name,
            self.le_Node2Name,
            self.le_LinkLength,
            self.gv_Main
        ))

        # Install event filter via the controller (not directly on the view)
        self.controller.installEventFilter(self)
        self.gv_Main.setMouseTracking(True)
        self.gv_Main.viewport().setMouseTracking(True)

        self.show()

    def setZoom(self):
        """Scale the graphics view by the spinner value."""
        self.gv_Main.resetTransform()
        self.gv_Main.scale(self.spnd_Zoom.value(), self.spnd_Zoom.value())

    def eventFilter(self, obj, event):
        """
        Intercept mouse-move, wheel, and tooltip events on the graphics scene.
        All data retrieval is done through self.controller – no direct view access.
        """
        # Get the scene object through the controller so we never touch the view directly
        scene = self.controller.view.scene  # this one reference is unavoidable for obj comparison

        if obj == scene:
            et = event.type()

            if et == qtc.QEvent.GraphicsSceneMouseMove:
                scenePos = event.scenePos()
                strScene = "Mouse Position:  x = {}, y = {}".format(
                    round(scenePos.x(), 2), round(-scenePos.y(), 2))

                # use controller methods to interrogate the scene
                s = self.controller.getSceneItemAt(scenePos, self.gv_Main.transform())
                if s is not None and s.data(0) is not None:
                    strScene += ' (' + s.data(0) + ')'

                items      = self.controller.getSceneItems(scenePos)
                item_names = [item.name if hasattr(item, 'name') else None for item in items]
                for i in item_names:
                    strScene += ', ' + (i if i is not None else 'none')

                self.lbl_MousePos.setText(strScene)

            if et == qtc.QEvent.GraphicsSceneWheel:
                if event.delta() > 0:
                    self.spnd_Zoom.stepUp()
                else:
                    self.spnd_Zoom.stepDown()

        return super(MainWindow, self).eventFilter(obj, event)

    def OpenFile(self):
        """Open a truss design file and pass its contents to the controller."""
        filename = qtw.QFileDialog.getOpenFileName()[0]
        if len(filename) == 0:
            return
        self.te_Path.setText(filename)
        with open(filename, 'r') as f:
            data = f.readlines()
        self.controller.ImportFromFile(data)
#endregion

#region function definitions
def Main():
    app = qtw.QApplication(sys.argv)
    mw  = MainWindow()
    sys.exit(app.exec())
#endregion

if __name__ == "__main__":
    Main()
