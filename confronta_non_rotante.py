"""Confronta da terminale il sensore non rotante con uno o più CSV standard a Degree fisso."""
from __future__ import annotations

import argparse
import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from analizza_dati import DATA, REPORTS, normalized_profile, numeric, read_csv

ROOT = Path(__file__).resolve().parent
METRICS = ["PM1", "PM2.5", "PM4", "PM10", "VOC", "NOX", "RH", "T"]
GRID = np.linspace(0, 1, 101)


def resolve_path(value: str) -> Path:
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = ROOT / path
    path = path.resolve()
    if not path.is_file():
        raise FileNotFoundError(f"File non trovato: {path}")
    return path


def safe_stem(path: Path) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "_", path.stem).strip("_")


def validate_pair(non_rotante_path: Path, non_rotante: pd.DataFrame, fixed_paths: list[Path], fixed_frames: list[pd.DataFrame]) -> None:
    if "Degree" in non_rotante.columns:
        raise ValueError(f"Il CSV del sensore non rotante contiene già Degree: {non_rotante_path.name}")
    if not ({"PM2.5", "PM10"} & set(non_rotante.columns)):
        raise ValueError(f"Il CSV del sensore non rotante non contiene PM2.5 o PM10: {non_rotante_path.name}")
    for path, df in zip(fixed_paths, fixed_frames):
        if "Degree" not in df.columns or "sample number" not in df.columns:
            raise ValueError(f"Il file normale deve avere sample number e Degree: {path.name}")
        degree = numeric(df, "Degree").dropna()
        if degree.empty or degree.nunique() != 1:
            raise ValueError(f"L'angolo non è costante nel file normale: {path.name}")


def make_plots(non_rotante_path: Path, non_rotante: pd.DataFrame, fixed_paths: list[Path],
               fixed_frames: list[pd.DataFrame], output: Path) -> list[dict]:
    output.mkdir(parents=True, exist_ok=True)
    stem = safe_stem(non_rotante_path)
    ref_profiles: dict[str, np.ndarray] = {}
    non_rotante_profiles: dict[str, np.ndarray] = {}
    for metric in METRICS:
        ref_profiles[metric] = np.vstack([normalized_profile(df, metric, GRID) for df in fixed_frames])
        non_rotante_profiles[metric] = normalized_profile(non_rotante, metric, GRID)

    # Time profiles: all traces are aligned to percentage of test duration.
    fig, axes = plt.subplots(2, 2, figsize=(13, 9), sharex=True)
    for ax, metric in zip(axes.flat, METRICS[:4]):
        curves = ref_profiles[metric]
        mean_ref = np.nanmean(curves, axis=0)
        for i, path in enumerate(fixed_paths):
            ax.plot(GRID * 100, curves[i], color="#4472C4", alpha=.22, linewidth=.8,
                    label="Singoli normali fissi" if i == 0 else None)
        ax.plot(GRID * 100, mean_ref, color="#4472C4", linewidth=2, label="Media normali fissi")
        if len(fixed_frames) > 1:
            ax.fill_between(GRID * 100, np.nanmin(curves, axis=0), np.nanmax(curves, axis=0),
                            color="#4472C4", alpha=.14, label="Intervallo normali fissi")
        ax.plot(GRID * 100, non_rotante_profiles[metric], color="#ED7D31", linewidth=1.8,
                label="Sensore non rotante")
        ax.set_title(metric)
        ax.set_ylabel("Valore misurato")
        ax.grid(True, alpha=.25)
    for ax in axes[-1, :]:
        ax.set_xlabel("Avanzamento relativo della prova (%)")
    handles, labels = axes.flat[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=4, bbox_to_anchor=(.5, 1.01))
    fig.suptitle(f"Profili temporali: sensore non rotante e Degree fisso\n{non_rotante_path.name}", y=1.07)
    fig.tight_layout()
    profile_file = output / f"profili_PM_{stem}.png"
    fig.savefig(profile_file, dpi=160, bbox_inches="tight")
    plt.close(fig)

    # Mean values use a separate panel per variable to retain each variable's scale.
    fig, axes = plt.subplots(2, 4, figsize=(15, 8))
    summary_rows = []
    for ax, metric in zip(axes.flat, METRICS):
        non_rotante_values = numeric(non_rotante, metric).dropna()
        fixed_values = [numeric(df, metric).dropna() for df in fixed_frames]
        fixed_means = np.array([values.mean() if len(values) else np.nan for values in fixed_values])
        non_rotante_mean = non_rotante_values.mean() if len(non_rotante_values) else np.nan
        normal_mean = np.nanmean(fixed_means) if np.isfinite(fixed_means).any() else np.nan
        normal_min = np.nanmin(fixed_means) if np.isfinite(fixed_means).any() else np.nan
        normal_max = np.nanmax(fixed_means) if np.isfinite(fixed_means).any() else np.nan
        if np.isfinite(non_rotante_mean):
            ax.bar(0, non_rotante_mean, color="#ED7D31", label="Sensore non rotante")
        if np.isfinite(normal_mean):
            ax.bar(1, normal_mean, color="#4472C4", label="Normali fissi")
            if normal_max > normal_min:
                ax.errorbar(1, normal_mean, yerr=[[normal_mean - normal_min], [normal_max - normal_mean]],
                            color="black", capsize=3, linewidth=1)
        ax.set_xticks([0, 1], ["Non rotante", "Degree fisso"])
        ax.set_title(metric)
        ax.grid(axis="y", alpha=.25)
        summary_rows.append({"non_rotante": str(non_rotante_path), "metrica": metric,
                             "media_non_rotante": non_rotante_mean, "mediana_non_rotante": non_rotante_values.median() if len(non_rotante_values) else np.nan,
                             "media_normali_fissi": normal_mean, "min_media_normali": normal_min,
                             "max_media_normali": normal_max,
                             "delta_pct_non_rotante_vs_normali": (non_rotante_mean / normal_mean - 1) * 100
                             if pd.notna(non_rotante_mean) and pd.notna(normal_mean) and normal_mean != 0 else np.nan})
    fig.suptitle(f"Confronto delle medie per variabile\n{non_rotante_path.name}")
    fig.tight_layout()
    means_file = output / f"medie_{stem}.png"
    fig.savefig(means_file, dpi=160, bbox_inches="tight")
    plt.close(fig)

    summary_file = output / f"riepilogo_{stem}.csv"
    pd.DataFrame(summary_rows).to_csv(summary_file, index=False, encoding="utf-8-sig")
    pair_rows = []
    for path, frame in zip(fixed_paths, fixed_frames):
        row = {"non_rotante": str(non_rotante_path), "normale_fisso": str(path),
               "angolo_fisso_degree": numeric(frame, "Degree").dropna().iloc[0]}
        for metric in METRICS:
            lv, fv = numeric(non_rotante, metric), numeric(frame, metric)
            lm, fm = lv.mean(), fv.mean()
            row[f"{metric}_media_non_rotante"] = lm
            row[f"{metric}_media_normale"] = fm
            row[f"{metric}_delta_pct"] = (lm / fm - 1) * 100 if pd.notna(lm) and pd.notna(fm) and fm != 0 else np.nan
        pair_rows.append(row)
    pd.DataFrame(pair_rows).to_csv(output / f"dettaglio_coppie_{stem}.csv", index=False, encoding="utf-8-sig")
    return [{"profili": profile_file, "medie": means_file, "riepilogo": summary_file}]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sensore-non-rotante", dest="sensore_non_rotante", required=True,
                        help="CSV del sensore non rotante (percorso assoluto o relativo al progetto).")
    parser.add_argument("--fixed", required=True, action="append",
                        help="CSV normale con Degree costante. Ripetere il flag per aggiungere riferimenti.")
    parser.add_argument("--output", type=Path, default=ROOT / "reports" / "confronti_sensore_non_rotante",
                        help="Cartella di output dei grafici e dei riepiloghi.")
    args = parser.parse_args()
    DATA.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    non_rotante_path = resolve_path(args.sensore_non_rotante)
    fixed_paths = [resolve_path(value) for value in args.fixed]
    non_rotante = read_csv(non_rotante_path)
    fixed_frames = [read_csv(path) for path in fixed_paths]
    validate_pair(non_rotante_path, non_rotante, fixed_paths, fixed_frames)
    outputs = make_plots(non_rotante_path, non_rotante, fixed_paths, fixed_frames, args.output.resolve())
    print(f"Sensore non rotante: {non_rotante_path}")
    for path in fixed_paths:
        print(f"Normale a Degree fisso: {path}")
    print(f"Grafici e riepiloghi salvati in: {args.output.resolve()}")
    print("Variabili nei grafici: PM1, PM2.5, PM4, PM10, VOC, NOX, RH, T")


if __name__ == "__main__":
    main()


