# MotorControls MATLAB & Simulink Workspace

Dedicated MATLAB/Simulink workspace for `XZ-Manipulator-Controls` motion-control modeling, system identification, closed-loop simulation, and thesis figure generation.

## Directory Layout

```text
MotorControls/matlab/
├── models/       # Planned Simulink plant, trajectory, and closed-loop models (.slx; currently .gitkeep placeholder)
├── scripts/      # Plain .m entry scripts (currently analyze_as5600_noise.m; runnable via `matlab -batch "..."`)
├── functions/    # Planned reusable .m helper functions (currently .gitkeep placeholder)
├── diagrams/     # Planned exported control-loop and system block diagrams (currently .gitkeep placeholder)
└── figures/      # Planned publication/thesis plots generated from bench records (currently .gitkeep placeholder)
```

## Conventions & AI-Agent Workflow

1. **Read-Only Bench Inputs:** Do not duplicate bench captures here. Read directly from `docs/testing/records/<run_dir>/` (`motion-characterize` runs emit `manifest.json`, `events.jsonl`, `trials.csv`, and `summary.json`; Stage 1/2 `stallguard_cli` bring-up runs store `diag_*.log`, `diag_*.json`, `*.png`, and `*.rrd`).
2. **Plain `.m` Sources of Truth:** Prefer plain `.m` scripts and functions over `.mlx` Live Scripts or binary `.fig` files so changes stay diffable and editable by CLI agents.
3. **Headless Execution:** Scripts under `scripts/` should accept input/output paths (or default to repo-relative paths) and run non-interactively:
   ```powershell
   matlab -batch "addpath(genpath('MotorControls/matlab')); <script_name>"
   ```
4. **Build Artifacts Ignored:** Simulink caches and scratch files (`slprj/`, `*.slxc`, `*.asv`, `*.autosave`, `*.mex*`, `*.mat`) are git-ignored at the repository root. Commit only source `.m`/`.slx` files and curated exported diagrams/figures.

## Planned Scope & Current Scripts

- **Active (`scripts/`):** `analyze_as5600_noise.m` — AS5600 encoder noise/FFT/PSD analysis from bench captures in `docs/testing/records/`.
- **Planned — Plant & Closed-Loop Modeling (`models/`):** X-axis (GT2 belt, 80 µsteps/mm), Z-axis (T8x8 lead screw, 400 µsteps/mm), and $\theta$-axis (direct NEMA 17, 3200 µsteps/rev) Simulink models with AS5600 12-bit quantization/INL, 2 ms polling delay, and supervisory step-loss recovery + endpoint trim loops.
- **Planned — Characterization Analysis & Thesis Graphics (`scripts/`, `functions/`, `diagrams/`, `figures/`):** Load `motion-characterize` outputs (`summary.json`, `trials.csv`, `events.jsonl`) for speed/accel envelope plotting, FFT resonance checks on `residual_usteps`, settle-time verification, and publication-grade figures.
