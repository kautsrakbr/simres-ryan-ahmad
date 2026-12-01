# SIMRES - Mini Simulator Black Oil 3 Fasa

Aplikasi desktop Python + PyQt6 untuk simulasi reservoir black oil tiga fasa
(minyak, air, gas) pada grid 2D satu lapisan. Model numeriknya mengikuti PRD
TM6110: fully implicit, backward Euler, beda hingga dua titik, upstream
mobility, Newton-Raphson dengan Jacobian perturbasi numerik, dan data PVT
SPE-1 (Odeh, 1981) seperti pada PRD kelompok.

## Menjalankan

Prasyarat: Python 3.11 atau lebih baru.

```bash
pip install -r requirements.txt
python app.py
```

Di Windows bisa juga double-click `Jalankan SIMRES.cmd`.

Dependensi: `PyQt6`, `numpy`, `scipy`, `pyqtgraph`.

## Build .exe (opsional)

```bash
pip install pyinstaller
pyinstaller --noconfirm --onedir --windowed --name SIMRES ^
  --add-data "assets;assets" app.py
```

Hasilnya ada di `dist/SIMRES/SIMRES.exe`. Seluruh folder `dist/SIMRES/` harus
tetap bersama, jangan hanya memindahkan file `.exe`-nya.

## Tampilan

- Rel kiri dengan kelompok halaman Model, Fluids, Solver, Analysis.
- Warna netral hampir hitam, aksen bone, tanpa gradient atau glassmorphism.
- Tipografi Bahnschrift untuk UI dan Cascadia Mono untuk angka.
- Penampil grid 3D software-rendered, sanggup 50 x 50 (2.500 sel) tanpa
  decimation, dengan orbit, zoom, pan, pemilihan sel, sumur, layer, dan
  legenda warna.
- Tampilan 2D / 3D, slider waktu, animasi timestep, dan inspector sel.

## Fitur

| Halaman | Isi |
|---|---|
| Overview | Ringkasan model, kesiapan input, preview 3D, hasil run terakhir |
| Grid and rock | Preset 5 x 5, 25 x 25, 50 x 50; dimensi, porositas, permeabilitas, kompresibilitas |
| Initial state | p0, Sw, Sg, So otomatis, initial oil/water/gas in place |
| PVT tables | Tabel SPE-1 dapat diedit, import/export CSV, kurva Bo, Bg, mu, Rso, model air |
| Rock-fluid | Corey relative permeability dan kurva air-minyak / gas-minyak |
| Wells | Producer/injector, rate atau BHP, Peaceman WI, pilih sel langsung di 3D |
| Numerics | Newton / quasi-Newton, toleransi, damping, linear solver, time stepping |
| Run | Progress, residual live, timestep ledger, log solver, statistik run |
| Field results | 3D/2D, properti p/So/Sw/Sg/q, slider waktu, layer, inspector sel |
| Production | Laju, kumulatif, tekanan, ekspor CSV |
| Validation | Input checks, connectivity, pola Jacobian, residual, convergence |
| Guide | Rumus, satuan, data PVT, dan alur kerja di dalam aplikasi |

## Rumus yang Dipakai

Unknown tiap sel: $p$, $S_w$, $S_g$, dengan $S_o = 1 - S_w - S_g$.

$$
\begin{aligned}
V_p &= \Delta x\,\Delta y\,h\,\phi\,[1 + c_f(p - p_{ref})] \\
T &= 0.006328\,\frac{2k_1k_2}{k_1+k_2}\,\frac{A}{L} \\
M_o &= \frac{k_{ro}}{\mu_o B_o},\quad M_w = \frac{k_{rw}}{\mu_w B_w},\quad M_g = \frac{k_{rg}}{\mu_g B_g}
\end{aligned}
$$

Residual material balance tiap fasa:

$$
\begin{aligned}
R_o &= \sum_j T M_o (p_j-p_i) - \frac{1}{\Delta t}\Delta\!\left(\frac{V_p S_o}{B_o}\right) - q_o \\
R_w &= \sum_j T M_w (p_j-p_i) - \frac{1}{\Delta t}\Delta\!\left(\frac{V_p S_w}{B_w}\right) - q_w \\
R_g &= \sum_j T (M_g + R_{so}M_o)(p_j-p_i) - \frac{1}{\Delta t}\Delta\!\left[V_p\left(\frac{S_g}{B_g} + \frac{R_{so}S_o}{B_o}\right)\right] - q_g
\end{aligned}
$$

Jacobian dirakit dengan coloured finite differences: sel satu warna tidak
pernah bertetangga, jadi cukup 5 warna untuk grid 2D (15 evaluasi residual per
Jacobian), bukan $3N$ evaluasi. Solver linear memakai sparse direct LU, dengan
opsi BiCGSTAB.

## Data PVT

Tabel minyak mengikuti SPE-1 pada PRD: 9 titik dari 14,7 sampai 5.014,7 psia
untuk $B_o$, $R_{so}$, dan $\mu_o$. Titik antara $B_g$ dan $\mu_g$ diinterpolasi
agar konsisten dengan nilai PRD pada 3.000 psia ($B_g = 1{,}0863\times10^{-3}$
rb/scf, $\mu_g = 0{,}0227$ cp) dan titik ujung 14,7 / 5.014,7 psia. Semua angka
bisa diedit di halaman PVT.

Air memakai kompresibilitas konstan:

$$
B_w = \frac{B_{w,ref}}{1 + c_w(p - p_{ref})}
$$

dengan $B_{w,ref} = 1{,}01$ rb/STB, $c_w = 3\times10^{-6}$ 1/psi,
$p_{ref} = 3.000$ psia, dan $\mu_w = 0{,}5$ cp.

Relative permeability memakai Corey dengan $S_{wc}=0{,}2$, $S_{or}=0{,}2$,
$S_{gc}=0{,}05$, $k_{rw,max}=0{,}4$, $k_{ro,max}=0{,}9$,
$k_{rg,max}=0{,}8$, dan $n_w=n_o=n_g=2$. Gravity dan capillary pressure
diabaikan sesuai PRD.

## Verifikasi Cepat

| Grid | Koneksi | nnz Jacobian |
|---|---:|---:|
| 5 x 5 | 40 | 945 |
| 25 x 25 | 1.200 | 27.225 |
| 50 x 50 | 4.900 | 110.700 |

Angka nnz dihitung dari pola stensil $9(N + 2N_c)$ dan diverifikasi di halaman
Validation. Pola Jacobian yang dirakit selalu simetris 100% karena semua entri
struktural disimpan, termasuk yang nilainya nol pada kondisi saturasi tertentu.

## Desain

Antarmuka mengikuti arah impeccable yang restraint: satu warna aksen (bone),
surface hitam netral, garis tipis, tanpa gradient/glassmorphism, tanpa grid
kartu berulang, dan tipografi non-standar (Bahnschrift + Cascadia Mono).
Angka memakai monospace agar mudah dipindai, dan warna data (oil/water/gas)
dipakai hanya di plot dan peta.

## Struktur

```text
app.py                  entry point
simres/core/            engine murni Python + numpy/scipy
  models.py             konfigurasi, data PRD, satuan
  engine.py             grid, PVT, Corey, residual, Jacobian, Newton, runner
  validation.py         input checks, symmetry, material balance
  io.py                 simpan/buka JSON, ekspor CSV
simres/ui/              PyQt6
  main_window.py        rail, top bar, page stack, footer
  theme.py              warna, font, QSS
  viewer3d.py           penampil grid 3D software-rendered
  widgets.py            komponen UI
  pages/                semua halaman
assets/icons/           ikon SVG kecil
```

## Catatan

- Sumur default berada di blok tengah: 1.225 pada 50 x 50 (i = 25, j = 25).
- Sumur dikomplesi di layer 1. Model multi-layer didukung untuk tampilan dan
  simulasi, tetapi completion sumur belum bisa dipilih per layer.
- Hasil run disimpan di memori dan bisa diekspor ke CSV. Project disimpan
  sebagai JSON berisi konfigurasi model, bukan hasil run.
- Untuk 50 x 50 dan 60 hari, run tipikal selesai dalam hitungan detik pada
  laptop biasa.
