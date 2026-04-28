#region imports
# Claude helped write this file
import math
from PyQt5 import QtWidgets as qtw
from PyQt5 import QtCore as qtc
from PyQt5 import QtGui as qtg
from GraphicsView_App import RigidLink, RigidPivotPoint
#endregion

#region helper classes
class Position():
    """3D position with vector arithmetic."""
    def __init__(self, pos=None, x=None, y=None, z=None):
        self.x = 0.0; self.y = 0.0; self.z = 0.0
        if pos is not None: self.x, self.y, self.z = pos
        self.x = x if x is not None else self.x
        self.y = y if y is not None else self.y
        self.z = z if z is not None else self.z

    def __eq__(self, other):
        return self.x == other.x and self.y == other.y and self.z == other.z
    def __add__(self, other):
        return Position((self.x+other.x, self.y+other.y, self.z+other.z))
    def __iadd__(self, other):
        if other in (float, int): self.x+=other; self.y+=other; self.z+=other; return self
        if type(other)==Position:  self.x+=other.x; self.y+=other.y; self.z+=other.z; return self
    def __sub__(self, other):
        return Position((self.x-other.x, self.y-other.y, self.z-other.z))
    def __isub__(self, other):
        if type(other) in (float,int): self.x-=other; self.y-=other; self.z-=other; return self
        if type(other)==Position: self.x-=other.x; self.y-=other.y; self.z-=other.z; return self
    def __mul__(self, other):
        if type(other) in (float,int): return Position((self.x*other, self.y*other, self.z*other))
        if type(other) is Position: return Position((self.x*other.x, self.y*other.y, self.z*other.z))
    def __rmul__(self, other): return self*other
    def __imul__(self, other):
        if type(other) in (float,int): self.x*=other; self.y*=other; self.z*=other; return self
    def __truediv__(self, other):
        if type(other) in (float,int): return Position((self.x/other, self.y/other, self.z/other))
    def __idiv__(self, other):
        if type(other) in (float,int): self.x/=other; self.y/=other; self.z/=other; return self

    def set(self, strXYZ=None, tupXYZ=None):
        if strXYZ is not None:
            cells = strXYZ.replace('(','').replace(')','').strip().split(',')
            self.x, self.y, self.z = float(cells[0]), float(cells[1]), float(cells[2])
        elif tupXYZ is not None:
            self.x, self.y, self.z = float(tupXYZ[0]), float(tupXYZ[1]), float(tupXYZ[2])
    def getTup(self): return (self.x, self.y, self.z)
    def getStr(self, nPlaces=3): return '{}, {}, {}'.format(round(self.x,nPlaces), round(self.y,nPlaces), round(self.z,nPlaces))
    def mag(self): return (self.x**2+self.y**2+self.z**2)**0.5
    def normalize(self):
        l=self.mag()
        if l>0: self.__idiv__(l)
    def getAngleRad(self):
        l=self.mag()
        if l<=0: return 0
        return math.acos(self.x/l) if self.y>=0 else 2*math.pi-math.acos(self.x/l)
    def getAngleDeg(self): return 180/math.pi*self.getAngleRad()


class Rectangle():
    def __init__(self, top=None, left=None, bottom=None, right=None):
        self.top    = 0 if top    is None else top
        self.left   = 0 if left   is None else left
        self.bottom = 0 if bottom is None else bottom
        self.right  = 0 if right  is None else right
    def height(self):  return self.top - self.bottom
    def width(self):   return self.right - self.left
    def centerY(self): return self.bottom + self.height()/2.0
    def centerX(self): return self.left   + self.width()/2.0


class Material():
    def __init__(self, uts=None, ys=None, modulus=None, staticFactor=None):
        self.uts = uts; self.ys = ys; self.E = modulus; self.staticFactor = staticFactor
#endregion

#region Node class
class Node():
    """
    Represents a joint in the truss.  Now supports an optional 'roller' constraint.
    Also stores the vertical reaction load due to link weights.
    """
    def __init__(self, name=None, position=None, support='pin'):
        """
        :param name:     Node label (string)
        :param position: Position object
        :param support:  'pin' (default) or 'roller'
        """
        self.name     = name
        self.position = position if position is not None else Position()
        self.support  = support          # 'pin' or 'roller'
        self.vertical_reaction = 0.0    # N – filled in after link weights are computed
        self.graphic  = RigidPivotPoint(position.x, position.y, 10, 30)

    def __eq__(self, other):
        return self.name == other.name and self.position == other.position
#endregion

#region Link class
class Link():
    """
    Structural link between two nodes.
    Now stores material name, cross-section width and thickness.
    """

    # density in lb/in^3 for each material
    DENSITY = {'steel': 0.284, 'aluminum': 0.098}

    def __init__(self, name="", node1="1", node2="2",
                 length=None, angleRad=None,
                 material='steel', width=2.0, thickness=0.25):
        """
        :param name:      Link identifier
        :param node1:     Name of first node
        :param node2:     Name of second node
        :param length:    Length in inches (computed later)
        :param angleRad:  Angle in radians (computed later)
        :param material:  'steel' or 'aluminum'
        :param width:     Cross-section width in inches
        :param thickness: Cross-section thickness in inches
        """
        self.name        = name
        self.node1_Name  = node1
        self.node2_Name  = node2
        self.length      = length
        self.angleRad    = angleRad
        self.material    = material.lower().strip()
        self.width       = width
        self.thickness   = thickness
        self.graphic     = RigidLink(0, 0, 1, 1)
        self.graphic.name = name

    def __eq__(self, other):
        return (self.node1_Name == other.node1_Name and
                self.node2_Name == other.node2_Name and
                self.length == other.length and
                self.angleRad == other.angleRad)

    def set(self, node1=None, node2=None, length=None, angleRad=None):
        self.node1_Name = node1; self.node2_Name = node2
        self.length = length;    self.angleRad   = angleRad

    def weight_lb(self):
        """
        Return the weight of this link in lbf.
        weight = density [lb/in^3] * cross-section area [in^2] * length [in]
        """
        if self.length is None:
            return 0.0
        density = self.DENSITY.get(self.material, 0.284)
        area    = self.width * self.thickness   # in^2
        return density * area * self.length     # lbf
#endregion

#region TrussModel
class TrussModel():
    """Stores all data for the truss: nodes, links, material, bounding rectangle."""
    def __init__(self):
        self.title    = None
        self.links    = []
        self.nodes    = []
        self.material = Material()
        self.rct      = Rectangle()

    def getNode(self, name):
        for n in self.nodes:
            if n.name == name:
                return n

    def getCenterPt(self):
        rct = Rectangle()
        rct.left = rct.right = self.nodes[0].position.x
        rct.top  = rct.bottom = self.nodes[0].position.y
        for n in self.nodes:
            if rct.left   > n.position.x: rct.left   = n.position.x
            if rct.right  < n.position.x: rct.right  = n.position.x
            if rct.top    < n.position.y: rct.top    = n.position.y
            if rct.bottom > n.position.y: rct.bottom = n.position.y
        self.rct = rct
#endregion

#region TrussView
class TrussView():
    """
    View class for the truss program.
    Draws the truss on a QGraphicsScene, builds the design report,
    and shows tooltips with link weight and node reaction information.
    """
    def __init__(self):
        self.scene = qtw.QGraphicsScene()
        self.le_LongLinkName   = qtw.QLineEdit()
        self.le_LongLinkNode1  = qtw.QLineEdit()
        self.le_LongLinkNode2  = qtw.QLineEdit()
        self.le_LongLinkLength = qtw.QLineEdit()
        self.te_Report = qtw.QTextEdit()
        self.gv = qtw.QGraphicsView()

        # pens
        self.penLink      = qtg.QPen(qtg.QColor("orange")); self.penLink.setWidth(1)
        self.penNode      = qtg.QPen(qtc.Qt.darkBlue); self.penNode.setStyle(qtc.Qt.SolidLine); self.penNode.setWidth(1)
        self.penLabel     = qtg.QPen(qtc.Qt.darkMagenta); self.penLabel.setStyle(qtc.Qt.SolidLine); self.penLabel.setWidth(1)
        self.penGridLines = qtg.QPen(); self.penGridLines.setWidth(1)
        self.penGridLines.setColor(qtg.QColor.fromHsv(197, 144, 228, alpha=50))
        # brushes
        self.brushLink  = qtg.QBrush(qtg.QColor.fromHsv(35, 255, 255, 64))
        self.brushPivot = qtg.QBrush(qtg.QColor.fromRgb(215, 215, 215, alpha=128))
        self.brushFill  = qtg.QBrush(qtc.Qt.darkRed)
        self.brushNode  = qtg.QBrush(qtg.QColor.fromCmyk(0, 0, 255, 0, alpha=100))
        self.brushGrid  = qtg.QBrush(qtg.QColor.fromHsv(87, 98, 245, alpha=128))

    def setDisplayWidgets(self, args):
        """
        :param args: (te_DesignReport, le_LinkName, le_Node1Name, le_Node2Name, le_LinkLength, gv_Main)
        """
        self.te_Report         = args[0]
        self.le_LongLinkName   = args[1]
        self.le_LongLinkNode1  = args[2]
        self.le_LongLinkNode2  = args[3]
        self.le_LongLinkLength = args[4]
        self.gv                = args[5]
        self.gv.setScene(self.scene)

    def displayReport(self, truss=None):
        """Write the truss design report to the text edit widget."""
        st  = '\tTruss Design Report\n'
        st += 'Title:  {}\n'.format(truss.title)
        st += 'Static Factor of Safety:  {:0.2f}\n'.format(truss.material.staticFactor)
        st += 'Ultimate Strength:  {:0.2f}\n'.format(truss.material.uts)
        st += 'Yield Strength:  {:0.2f}\n'.format(truss.material.ys)
        st += 'Modulus of Elasticity:  {:0.2f}\n'.format(truss.material.E)
        st += '_____________Link Summary________________\n'
        st += 'Link\t(1)\t(2)\tLength\tAngle\tMaterial\tWeight(lb)\n'
        longest = None
        for l in truss.links:
            if longest is None or l.length > longest.length:
                longest = l
            st += '{}\t{}\t{}\t{:0.2f}\t{:0.2f}\t{}\t{:0.3f}\n'.format(
                l.name, l.node1_Name, l.node2_Name,
                l.length, l.angleRad, l.material, l.weight_lb())
        self.te_Report.setText(st)
        if longest:
            self.le_LongLinkName.setText(longest.name)
            self.le_LongLinkLength.setText("{:0.2f}".format(longest.length))
            self.le_LongLinkNode1.setText(longest.node1_Name)
            self.le_LongLinkNode2.setText(longest.node2_Name)

    def buildScene(self, truss=None):
        """Clear and redraw the truss scene."""
        truss.getCenterPt()
        rct = truss.rct
        rct.left -= 50; rct.right += 50; rct.top += 50; rct.bottom -= 50

        self.scene.clear()
        self.drawAGrid(DeltaX=10, DeltaY=10, Height=abs(rct.height()), Width=abs(rct.width()),
                       CenterX=0, CenterY=0)
        self.drawLinks(truss=truss)
        self.drawNodes(truss=truss)

    def drawAGrid(self, DeltaX=10, DeltaY=10, Height=320, Width=180, CenterX=120, CenterY=60):
        Pen = self.penGridLines; Brush = self.brushGrid
        height = Height; width  = Width
        left   = CenterX - width  / 2.0
        right  = CenterX + width  / 2.0
        top    = CenterY - height / 2.0
        bottom = CenterY + height / 2.0

        if Brush is not None:
            rect = qtw.QGraphicsRectItem(left, top, width, height)
            rect.setBrush(Brush); rect.setPen(Pen)
            self.scene.addItem(rect)
        x = left
        while x <= right:
            l = qtw.QGraphicsLineItem(x, top, x, bottom); l.setPen(Pen); self.scene.addItem(l); x += DeltaX
        y = bottom
        while y >= top:
            l = qtw.QGraphicsLineItem(left, y, right, y); l.setPen(Pen); self.scene.addItem(l); y -= DeltaY

    def drawLinks(self, truss=None):
        """Draw each link and attach a rich tooltip including weight."""
        truss.getCenterPt()
        rct    = truss.rct
        offset = Position(x=rct.centerX(), y=rct.centerY())
        for l in truss.links:
            n1 = truss.getNode(l.node1_Name)
            n2 = truss.getNode(l.node2_Name)
            l.graphic = RigidLink(
                n1.position.x - offset.x, -(n1.position.y - offset.y),
                n2.position.x - offset.x, -(n2.position.y - offset.y),
                radius=3, pen=self.penLink, brush=self.brushLink,
                name="link name = " + l.name)

            # rich tooltip showing name, endpoints, angle, material, weight
            start = '({:0.3f}, {:0.3f})'.format(n1.position.x - offset.x, -(n1.position.y - offset.y))
            end   = '({:0.3f}, {:0.3f})'.format(n2.position.x - offset.x, -(n2.position.y - offset.y))
            tt  = 'link name = {}\n'.format(l.name)
            tt += 'start: {}\n'.format(start)
            tt += 'end: {}\n'.format(end)
            tt += 'length: {:0.3f}\n'.format(l.length if l.length else 0)
            tt += 'angle: {:0.3f}\n'.format(math.degrees(l.angleRad) if l.angleRad else 0)
            tt += 'material: {}\n'.format(l.material)
            tt += 'width x thickness: {:0.2f}" x {:0.2f}"\n'.format(l.width, l.thickness)
            tt += 'weight: {:0.3f} lb'.format(l.weight_lb())
            l.graphic.setToolTip(tt)
            l.graphic.setAcceptHoverEvents(True)
            self.scene.addItem(l.graphic)

    def drawNodes(self, truss=None):
        """Draw each node; roller at the Right node, pin elsewhere. Tooltip shows reaction."""
        truss.getCenterPt()
        rct    = truss.rct
        offset = Position(x=rct.centerX(), y=rct.centerY())
        for n in truss.nodes:
            x  = n.position.x - offset.x
            y  = n.position.y - offset.y
            tt = "Node: {}\n".format(n.name)
            tt += "Support: {}\n".format(n.support)
            tt += "Vertical reaction (link weight): {:0.3f} lb".format(n.vertical_reaction)

            if n.name.lower() == 'right':
                # roller support – draw a slightly different symbol (rotated pivot)
                n.graphic = RigidPivotPoint(x, -y, 10, 18, brush=self.brushPivot, name=n.name)
                n.graphic.setToolTip(tt)
                n.graphic.setAcceptHoverEvents(True)
                self.scene.addItem(n.graphic)
            elif n.name.lower() == 'left':
                n.graphic = RigidPivotPoint(x, -y, 10, 18, brush=self.brushPivot, name=n.name)
                n.graphic.setToolTip(tt)
                n.graphic.setAcceptHoverEvents(True)
                self.scene.addItem(n.graphic)
            self.drawALabel(x=x - 5, y=y + 15, str=n.name, pen=self.penLabel)

    def drawALabel(self, x, y, str='', pen=None, brush=None, tip=None):
        lbl = qtw.QGraphicsTextItem(str)
        w = lbl.boundingRect().width(); h = lbl.boundingRect().height()
        lbl.setX(x - w / 2.0); lbl.setY(-y - h / 2.0)
        if tip   is not None: lbl.setToolTip(tip)
        if pen   is not None: lbl.setDefaultTextColor(pen.color())
        if brush is not None:
            bkg = qtw.QGraphicsRectItem(lbl.x(), lbl.y(), w, h)
            bkg.setBrush(brush); bkg.setPen(qtg.QPen(brush.color()))
            self.scene.addItem(bkg)
        self.scene.addItem(lbl)

    def drawACircle(self, centerX, centerY, Radius, angle=0, brush=None, pen=None, name=None, tooltip=None):
        ellipse = qtw.QGraphicsEllipseItem(centerX-Radius, -1.0*(centerY+Radius), 2*Radius, 2*Radius)
        if pen     is not None: ellipse.setPen(pen)
        if brush   is not None: ellipse.setBrush(brush)
        if name    is not None: ellipse.setData(0, name)
        if tooltip is not None: ellipse.setToolTip(tooltip)
        self.scene.addItem(ellipse)
#endregion

#region TrussController
class TrussController():
    """
    Controller for the truss structural design program.
    Follows MVC: all calls from the app go to the controller only.
    """
    def __init__(self):
        self.truss = TrussModel()
        self.view  = TrussView()

    def ImportFromFile(self, data):
        """
        Parse the truss input file and build nodes and links.
        Supports the enhanced link format: name, node1, node2, material, width, thickness.
        Sets the Right node to a roller support.

        :param data: list of strings (lines) read from the file
        """
        self.truss = TrussModel()
        for L in data:
            L = L.strip()
            if L.find('#') == 0 or len(L) == 0:
                continue
            Cells = L.split(',')
            if len(Cells) <= 1:
                continue

            kw = Cells[0].lower()
            if 'title' in kw:
                self.truss.title = Cells[1].strip().strip("'")
            elif 'material' in kw:
                sut = float(Cells[1]); sy = float(Cells[2]); E = float(Cells[3])
                self.truss.material = Material(uts=sut, ys=sy, modulus=E)
            elif 'static' in kw:
                self.truss.material.staticFactor = float(Cells[1])
            elif 'node' in kw:
                name = Cells[1].strip()
                x    = float(Cells[2]); y = float(Cells[3])
                # Right node gets roller support; Left and all others get pin
                support = 'roller' if name.lower() == 'right' else 'pin'
                self.truss.nodes.append(Node(name=name, position=Position(x=x, y=y), support=support))
            elif 'link' in kw:
                name = Cells[1].strip()
                n1   = Cells[2].strip()
                n2   = Cells[3].strip()
                # read optional material/width/thickness columns if present
                mat  = Cells[4].strip().lower() if len(Cells) > 4 else 'steel'
                wid  = float(Cells[5]) if len(Cells) > 5 else 2.0
                thk  = float(Cells[6]) if len(Cells) > 6 else 0.25
                self.truss.links.append(Link(name=name, node1=n1, node2=n2,
                                             material=mat, width=wid, thickness=thk))

        self.calcLinkVals()
        self.calcNodeReactions()
        self.displayReport()
        self.drawTruss()

    def calcLinkVals(self):
        """Compute length and angle for each link from node positions."""
        for l in self.truss.links:
            n1 = self.getNode(l.node1_Name)
            n2 = self.getNode(l.node2_Name)
            if n1 and n2:
                r = n2.position - n1.position
                l.length   = r.mag()
                l.angleRad = r.getAngleRad()

    def calcNodeReactions(self):
        """
        Distribute link weights to the connected nodes (half to each end),
        then sum per node to get the vertical reaction at Left and Right supports.
        """
        for n in self.truss.nodes:
            n.vertical_reaction = 0.0

        for l in self.truss.links:
            half_weight = l.weight_lb() / 2.0
            n1 = self.getNode(l.node1_Name)
            n2 = self.getNode(l.node2_Name)
            if n1: n1.vertical_reaction += half_weight
            if n2: n2.vertical_reaction += half_weight

    # region scene event handlers (called by Truss_App event filter via controller only)
    def getSceneItemAt(self, scenePos, transform):
        """Return the scene item at the given scene position."""
        return self.view.scene.itemAt(scenePos, transform)

    def getSceneItems(self, scenePos):
        """Return all scene items at the given scene position."""
        return self.view.scene.items(scenePos)

    def installEventFilter(self, obj):
        """Install an event filter on the scene."""
        self.view.scene.installEventFilter(obj)
    # endregion

    # region helpers
    def hasNode(self, name):
        return any(n.name == name for n in self.truss.nodes)

    def getNode(self, name):
        for n in self.truss.nodes:
            if n.name == name: return n

    def addNode(self, node):
        self.truss.nodes.append(node)

    def addLink(self, link):
        self.truss.links.append(link)

    def setDisplayWidgets(self, args):
        self.view.setDisplayWidgets(args)

    def displayReport(self):
        self.view.displayReport(truss=self.truss)

    def drawTruss(self):
        self.view.buildScene(truss=self.truss)
    # endregion
#endregion
