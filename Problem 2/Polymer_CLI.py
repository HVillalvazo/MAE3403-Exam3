#region imports
# Claude helped write this file
import math
import random as rnd
import numpy as np
from datetime import datetime
from copy import deepcopy as dc
#endregion

#region class definitions
class Position():
    """
    Holds a position in 3D space with vector arithmetic support.
    """
    def __init__(self, pos=None, x=None, y=None, z=None):
        self.x = 0.0
        self.y = 0.0
        self.z = 0.0
        if pos is not None:
            self.x, self.y, self.z = pos
        self.x = x if x is not None else self.x
        self.y = y if y is not None else self.y
        self.z = z if z is not None else self.z

    def __add__(self, other):
        return Position((self.x + other.x, self.y + other.y, self.z + other.z))

    def __iadd__(self, other):
        if other in (float, int):
            self.x += other; self.y += other; self.z += other; return self
        if type(other) == Position:
            self.x += other.x; self.y += other.y; self.z += other.z; return self

    def __sub__(self, other):
        return Position((self.x - other.x, self.y - other.y, self.z - other.z))

    def __isub__(self, other):
        if type(other) in (float, int):
            self.x -= other; self.y -= other; self.z -= other; return self
        if type(other) == Position:
            self.x -= other.x; self.y -= other.y; self.z -= other.z; return self

    def __mul__(self, other):
        if type(other) in (float, int):
            return Position((self.x * other, self.y * other, self.z * other))
        if type(other) is Position:
            return Position((self.x * other.x, self.y * other.y, self.z * other.z))

    def __rmul__(self, other):
        return self * other

    def __imul__(self, other):
        if type(other) in (float, int):
            self.x *= other; self.y *= other; self.z *= other; return self

    def __truediv__(self, other):
        if type(other) in (float, int):
            return Position((self.x / other, self.y / other, self.z / other))

    def __idiv__(self, other):
        if type(other) in (float, int):
            self.x /= other; self.y /= other; self.z /= other; return self

    def mag(self):
        return (self.x**2 + self.y**2 + self.z**2)**0.5

    def normalize(self):
        l = self.mag()
        if l > 0:
            self.__idiv__(l)

    def getRndDir(self):
        """Return a unit vector in a uniformly random direction in 3D."""
        # Use Box-Muller / normal distribution for uniform sphere sampling
        v = Position(x=rnd.gauss(0,1), y=rnd.gauss(0,1), z=rnd.gauss(0,1))
        v.normalize()
        return v

    def getRndPosOnSphere(self, radius=1.0):
        """Return a random point on a sphere of given radius centered at self."""
        rndVec = radius * self.getRndDir()
        return self + rndVec

    def distTo(self, p2=None):
        if p2 is None:
            return self.mag()
        return (self - p2).mag()

    def getStr(self, nPlaces=3):
        fmt = '{:.' + str(nPlaces) + 'f}'
        return (fmt + ', ' + fmt + ', ' + fmt).format(self.x, self.y, self.z)


class molecule():
    """
    Represents a single monomer unit (mer) in the polymer chain.
    :param molecularWeight: MW in Daltons (g/mol)
    :param position: Location in 3D space
    """
    def __init__(self, molecularWeight=14, position=None):
        self.MW = molecularWeight
        self.position = position if position is not None else Position()


class macroMolecule():
    """
    Represents a poly(ethylene) macromolecule using the freely jointed chain model.
    Degree of polymerization N is drawn from a normal distribution N(mean_N, 0.1*mean_N)
    to allow PDI calculation.

    :param mean_N:         Target (mean) degree of polymerization
    :param segmentLength:  C-C bond length in meters (default 0.154 nm)
    :param merWt:          Molecular weight of CH2 mer in g/mol (default 14)
    """
    def __init__(self, mean_N=1000, segmentLength=0.154e-9, merWt=14):
        self.merWt = merWt
        self.segmentLength = segmentLength
        # Draw N from normal distribution with std = 0.1 * mean_N  (for PDI)
        self.N = max(2, int(round(rnd.gauss(mean_N, 0.1 * mean_N))))
        self.MW = self.N * merWt + 2  # +2 for terminal H atoms
        self.centerOfMass    = Position()
        self.radiusOfGyration = 0.0
        self.endToEndDistance = 0.0
        self.mers = []

    def freelyJointedChainModel(self):
        """
        Simulate the polymer chain by the freely jointed chain model.
        Calculates center of mass, radius of gyration, and end-to-end distance.
        """
        # Step 1 – pin first mer at origin
        lastPosition = Position(x=0, y=0, z=0)
        self.mers = []

        # Steps 2, 3, 4 – place each mer randomly
        for n in range(self.N):
            m = molecule(molecularWeight=self.merWt)
            # terminal mers have one extra H
            m.MW += 1 if (n == 0 or n == (self.N - 1)) else 0
            m.position = lastPosition.getRndPosOnSphere(self.segmentLength)
            self.mers.append(m)
            lastPosition = m.position

        # Step 5 – compute structural metrics
        total_mass = sum(m.MW for m in self.mers)
        com = Position()
        for m in self.mers:
            com = com + m.MW * m.position
        self.centerOfMass = com / total_mass

        self.endToEndDistance = (self.mers[0].position - self.mers[-1].position).mag()

        Rg2 = sum(m.MW * (m.position.distTo(self.centerOfMass))**2 for m in self.mers) / total_mass
        self.radiusOfGyration = math.sqrt(Rg2)
#endregion

#region CLI program
def main():
    """
    Command-line interface for the freely jointed chain polymer simulation.
    Prompts the user for degree of polymerization and number of molecules,
    then prints the average and std-dev of key metrics.
    """
    # -- User prompts with defaults shown in parentheses --
    try:
        N_str = input("degree of polymerization (1000)?: ").strip()
        N = int(N_str) if N_str else 1000
    except ValueError:
        N = 1000

    try:
        num_str = input("How many molecules (50)?: ").strip()
        num_molecules = int(num_str) if num_str else 50
    except ValueError:
        num_molecules = 50

    # -- Run simulation --
    molecules = []
    for _ in range(num_molecules):
        mm = macroMolecule(mean_N=N)
        mm.freelyJointedChainModel()
        molecules.append(mm)

    # -- Gather metrics --
    com_x = np.mean([mm.centerOfMass.x for mm in molecules])
    com_y = np.mean([mm.centerOfMass.y for mm in molecules])
    com_z = np.mean([mm.centerOfMass.z for mm in molecules])

    # Convert to nm (center of mass) and µm (distances)
    nm = 1e9   # m -> nm
    um = 1e6   # m -> µm

    etoe_vals = np.array([mm.endToEndDistance * um for mm in molecules])
    rg_vals   = np.array([mm.radiusOfGyration  * um for mm in molecules])
    mw_vals   = np.array([mm.MW for mm in molecules])

    # PDI = Mw_bar / Mn_bar  (weight-average / number-average molecular weight)
    Mn = np.mean(mw_vals)
    Mw = np.mean(mw_vals**2) / Mn
    PDI = Mw / Mn

    # -- Display results --
    print(f"\nMetrics for {num_molecules} molecules of degree of polymerization = {N}")
    print(f"Avg. Center of Mass (nm) = {com_x*nm:.3f}, {com_y*nm:.3f}, {com_z*nm:.3f}")
    print(f"End-to-end distance (\u03bcm):")
    print(f"  Average   = {etoe_vals.mean():.3f}")
    print(f"  Std. Dev. = {etoe_vals.std():.3f}")
    print(f"Radius of gyration (\u03bcm):")
    print(f"  Average   = {rg_vals.mean():.3f}")
    print(f"  Std. Dev. = {rg_vals.std():.3f}")
    print(f"PDI = {PDI:.2f}")
#endregion

if __name__ == '__main__':
    main()
