"""In-app guide with the equations used by the engine."""

from __future__ import annotations

from PyQt6.QtCore import QUrl
from PyQt6.QtWidgets import QHBoxLayout, QPushButton, QTextBrowser, QVBoxLayout, QWidget

from ..theme import BORDER, SURFACE, TEXT, TEXT_2, TEXT_3
from ..widgets import PageHeader, label
from .base import SplitPage


HTML = """
<style>
  body { color: #A3A7AE; font-family: Bahnschrift, Segoe UI; font-size: 13px; line-height: 1.65; }
  h1 { color: #EDEAE4; font-size: 22px; font-weight: 400; margin: 4px 0 12px 0; }
  h2 { color: #EDEAE4; font-size: 15px; font-weight: 600; margin: 26px 0 8px 0; }
  h3 { color: #C9CCD1; font-size: 13px; font-weight: 600; margin: 16px 0 5px 0; }
  p { margin: 6px 0; }
  a { color: #E8E2D6; text-decoration: none; }
  code { font-family: "Cascadia Mono", Consolas; font-size: 11px; color: #D8D3C8; background: #0A0A0B; padding: 1px 4px; }
  .eq { font-family: "Cascadia Mono", Consolas; font-size: 11px; color: #EDEAE4; background: #0A0A0B;
        border: 1px solid #24272B; padding: 10px 12px; margin: 8px 0; line-height: 1.75; }
  .note { color: #747981; font-size: 11px; }
  table { border-collapse: collapse; margin: 8px 0; }
  td, th { border-bottom: 1px solid #24272B; padding: 5px 14px 5px 0; text-align: left; }
  th { color: #747981; font-family: "Cascadia Mono", Consolas; font-size: 9px; font-weight: 600; }
  ul, ol { margin: 6px 0 6px 18px; padding: 0; }
  li { margin: 3px 0; }
</style>
<h1>SIMRES field guide</h1>
<p>This is a compact black-oil simulator for the TM6110 project. The model is fully implicit,
two-point finite difference in space, upstream mobility, and backward Euler in time.</p>

<h2>Quick start</h2>
<ol>
  <li><a href="page:grid">Grid and rock</a> - choose 5 x 5, 25 x 25 or 50 x 50, set cell size and permeability.</li>
  <li><a href="page:initial">Initial state</a> - set p0, Sw and Sg. So is always 1 - Sw - Sg.</li>
  <li><a href="page:pvt">PVT</a> - the SPE-1 table is loaded. Edit it or import a CSV.</li>
  <li><a href="page:rock">Rock-fluid</a> - Corey relative permeability. No capillary pressure.</li>
  <li><a href="page:wells">Wells</a> - click a cell to move the completion, choose rate or BHP control.</li>
  <li><a href="page:numerics">Numerics</a> - Newton or quasi-Newton, tolerances and time stepping.</li>
  <li><a href="page:run">Run</a> - watch residual, timestep cuts and the solver log.</li>
  <li><a href="page:results">Field results</a> - orbit the 3D grid, scrub time, inspect cells.</li>
</ol>

<h2>Model and units</h2>
<p>One cell carries three unknowns: pressure <code>p</code>, water saturation <code>Sw</code> and gas
saturation <code>Sg</code>. Oil saturation is not an independent unknown. The unit set is ft, psia, md,
cp, day, STB and scf. Reservoir volume is in cubic feet, so formation volume factors are multiplied by
5.615 when they enter the accumulation term.</p>
<div class="eq">
So = 1 - Sw - Sg<br>
Vp = dx dy h phi [1 + cf (p - pref)]<br>
T = 0.006328 * (2 k1 k2 / (k1 + k2)) * A / L<br>
M_o = kro / (mu_o Bo),  M_w = krw / (mu_w Bw),  M_g = krg / (mu_g Bg)
</div>
<p class="note">The constant 0.006328 is the field-unit Darcy constant for rcf, cp, md, ft, psi and day.
It equals 0.001127 x 5.615.</p>

<h2>Residual equations</h2>
<p>The residual is the material balance for each phase in each block. Positive well rates are production;
negative rates are injection. The gas residual contains both free gas and dissolved gas.</p>
<div class="eq">
Ro = sum_j T M_o (p_j - p_i) - (1/dt)[ Vp So / Bo - (Vp So / Bo)^n ] - q_o<br>
Rw = sum_j T M_w (p_j - p_i) - (1/dt)[ Vp Sw / Bw - (Vp Sw / Bw)^n ] - q_w<br>
Rg = sum_j T (M_g + Rso M_o)(p_j - p_i)<br>
&nbsp;&nbsp;&nbsp;&nbsp; - (1/dt)[ Vp (Sg/Bg + Rso So/Bo) - previous ] - q_g
</div>
<p>Upstream weighting selects the mobility from the block with the higher potential. With gravity and
capillary pressure disabled, the potential difference is simply the pressure difference.</p>

<h2>Wells</h2>
<p>The default producer is a fixed oil-rate source at the centre block. Water and gas are allocated with
the mobility ratio at the well block, which is the same split implied by a Peaceman rate equation. BHP
control uses the Peaceman index:</p>
<div class="eq">
WI = 0.006328 * 2 pi k h / (ln(re/rw) + skin)<br>
re = 0.14 sqrt(dx^2 + dy^2)<br>
q_o = WI M_o (p_cell - p_wf),  q_w = WI M_w (p_cell - p_wf)<br>
q_g = WI M_g (p_cell - p_wf) + Rso q_o
</div>

<h2>Jacobian and Newton</h2>
<p>The Jacobian is assembled with coloured finite differences. Cells of the same colour are never
neighbours, so all cells in one colour can be perturbed in a single residual evaluation. A 2D grid needs
5 colours and a stacked grid needs 7. Each fresh Jacobian therefore costs 15 or 21 residual evaluations,
not 3N.</p>
<div class="eq">
J dx = -R<br>
p &lt;- clip(p + alpha_p dx_p, 14.7, 25000)<br>
Sw, Sg &lt;- clip(S + alpha_s dx_S, 0, 1), then renormalise if Sw + Sg &gt; 1<br>
converged when max|R| / scale &lt;= tolerance
</div>

<h2>PVT data</h2>
<p>The starting table is the SPE-1 (Odeh, 1981) black-oil sample used by the group PRD: nine pressure
points from 14.7 to 5014.7 psia, with Rso active and Rsw = 0. Water uses a constant compressibility:</p>
<div class="eq">
Bw = Bw_ref / (1 + cw (p - p_ref))<br>
Bw_ref = 1.01 rb/STB, cw = 3e-6 1/psi, p_ref = 3000 psia, mu_w = 0.5 cp
</div>

<h2>Relative permeability</h2>
<div class="eq">
Sw* = clip((Sw - Swc) / (1 - Swc - Sor), 0, 1)<br>
krw = krw_max (Sw*)^nw<br>
kro = kro_max [clip((So - Sor)/(1 - Swc - Sor), 0, 1)]^no<br>
krg = krg_max [clip((Sg - Sgc)/(1 - Swc - Sgc - Sor), 0, 1)]^ng
</div>

<h2>Validation checks</h2>
<table>
<tr><th>Check</th><th>What it proves</th></tr>
<tr><td>Connectivity</td><td>2 Nx Ny - Nx - Ny connections for one layer; no-flow edges have no phantom cells.</td></tr>
<tr><td>Pattern symmetry</td><td>J_ij and J_ji have the same sparsity pattern for a centred well.</td></tr>
<tr><td>Material balance</td><td>Initial in place minus final in place minus produced volume is near zero.</td></tr>
<tr><td>Residual</td><td>Each phase residual is below the normalised tolerance at the accepted step.</td></tr>
<tr><td>Timestep</td><td>Rejected steps are cut, accepted steps grow, and the run stops before dt_min.</td></tr>
</table>

<h2>Project files</h2>
<p>Projects are saved as JSON with the grid, PVT table, water model, Corey parameters, wells and solver
settings. Results can be exported as a history CSV or a snapshot CSV. The 3D viewer is software-rendered
and handles 50 x 50 without decimation.</p>

<h2>Keyboard</h2>
<table>
<tr><td>Ctrl+R / F5</td><td>Run simulation</td></tr>
<tr><td>Ctrl+S</td><td>Save project</td></tr>
<tr><td>Ctrl+O</td><td>Open project</td></tr>
<tr><td>Ctrl+N</td><td>New project</td></tr>
<tr><td>R</td><td>Reset the 3D camera (viewer focused)</td></tr>
</table>
"""


class GuidePage(SplitPage):
    def __init__(self, state, parent=None):
        super().__init__(state, parent)
        header = PageHeader(
            "Reference",
            "Guide",
            "The equations, data and checks behind the interface.",
        )
        self.root.addWidget(header)
        wrap = QWidget()
        row = QHBoxLayout(wrap)
        row.setContentsMargins(0, 0, 0, 0)
        row.addStretch(1)
        self.browser = QTextBrowser()
        self.browser.setObjectName("GuideBody")
        self.browser.setOpenExternalLinks(False)
        self.browser.setHtml(HTML)
        self.browser.setMinimumWidth(620)
        self.browser.setMaximumWidth(720)
        self.browser.anchorClicked.connect(self._anchor)
        row.addWidget(self.browser, 1)
        row.addStretch(1)
        self.root.addWidget(wrap, 1)

    def _anchor(self, url: QUrl) -> None:
        text = url.toString()
        if text.startswith("page:"):
            self.navigate.emit(text.split(":", 1)[1])
