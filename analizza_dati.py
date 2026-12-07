"""Analisi ripetibile dei CSV VICTOR: serie temporali, polari e riepiloghi."""
from __future__ import annotations

import argparse
import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
REPORTS = ROOT / "reports"
POLLUTANTS = ["PM1", "PM2.5", "PM4", "PM10"]
POLAR_VARIABLES = [*POLLUTANTS, "VOC", "NOX", "RH", "T"]
EXPECTED = ["sample number", "sampling time", "Degree", *POLLUTANTS, "VOC", "NOX", "RH", "T"]


def metadata(path: Path) -> dict:
    text = path.stem.upper()
    direction = "CCW" if re.search(r"\bCCW\b", text) else ("CW" if re.search(r"\bCW\b", text) else "non indicato")
    source_match = re.search(r"S\s*=\s*(ON|OFF)", text)
    velocity_match = re.search(r"V\s*=\s*(FIXED|FIX|MIN|MID|MAX|LOW|HIGH)", text)
    velocity = velocity_match.group(1) if velocity_match else "non indicata"
    if velocity == "FIX":
        velocity = "FIXED"
    return {"esperimento": path.parent.name, "file": path.name,
            "sorgente": source_match.group(1) if source_match else "non indicata",
            "velocita": velocity, "rotazione": direction}


def read_csv(path: Path) -> pd.DataFrame:
    # utf-8-sig handles BOM; delimiter inference also accepts exports from the non-rotating sensor.
    try:
        df = pd.read_csv(path, encoding="utf-8-sig", sep=None, engine="python")
    except UnicodeDecodeError:
        df = pd.read_csv(path, encoding="cp1252", sep=None, engine="python")
    df.columns = [str(c).strip() for c in df.columns]
    # non_rotante E2x exports use different names for environmental channels.
    aliases = {"RHPM": "RH", "TPM": "T", "VOCi": "VOC", "NOXi": "NOX",
               "ladata": "data", "orario": "ora"}
    df = df.rename(columns={key: value for key, value in aliases.items() if key in df.columns and value not in df.columns})
    return df


def numeric(df: pd.DataFrame, column: str) -> pd.Series:
    if column not in df:
        return pd.Series(dtype=float)
    return pd.to_numeric(df[column].replace({"None": np.nan, "none": np.nan, "": np.nan}), errors="coerce")


def save_timeseries(df: pd.DataFrame, path: Path, dest: Path, meta: dict) -> None:
    x = numeric(df, "sample number")
    if x.empty or x.isna().all():
        x = pd.Series(np.arange(1, len(df) + 1), index=df.index, dtype=float)
        xlabel = "Numero campione (indice riga; sensore non rotante)"
    else:
        xlabel = "Numero campione"
    fig, axes = plt.subplots(3, 1, figsize=(12, 10), sharex=True)
    for col in POLLUTANTS:
        y = numeric(df, col)
        if not y.empty and y.notna().any():
            axes[0].plot(x, y, linewidth=1.1, label=col)
    axes[0].set_ylabel("Particolato")
    axes[0].legend(ncol=4, loc="upper right")
    for col in ["VOC", "NOX"]:
        y = numeric(df, col)
        if not y.empty and y.notna().any():
            axes[1].plot(x, y, linewidth=1.1, label=col)
    axes[1].set_ylabel("Indice")
    if axes[1].lines:
        axes[1].legend(loc="upper right")
    for col in ["RH", "T"]:
        y = numeric(df, col)
        if not y.empty and y.notna().any():
            axes[2].plot(x, y, linewidth=1.1, label=col)
    axes[2].set_ylabel("RH / T")
    if axes[2].lines:
        axes[2].legend(loc="upper right")
    for ax in axes:
        ax.grid(True, alpha=.25)
    axes[-1].set_xlabel(xlabel)
    title = f"{meta['esperimento']} — {path.stem}\nSorgente: {meta['sorgente']} | Velocità: {meta['velocita']} | Rotazione: {meta['rotazione']}"
    fig.suptitle(title, fontsize=11)
    fig.tight_layout()
    fig.savefig(dest, dpi=150, bbox_inches="tight")
    plt.close(fig)


def save_polar(df: pd.DataFrame, path: Path, dest: Path, meta: dict, variable: str) -> bool:
    degree, values = numeric(df, "Degree"), numeric(df, variable)
    if degree.empty or values.empty:
        return False
    valid = degree.notna() & values.notna()
    if valid.sum() < 3 or degree[valid].nunique() < 3:
        return False
    theta = np.deg2rad(degree[valid].to_numpy())
    values = values[valid].to_numpy()
    fig = plt.figure(figsize=(8, 7))
    ax = fig.add_subplot(111, projection="polar")
    scatter = ax.scatter(theta, values, c=values, cmap="plasma", s=12, alpha=.8)
    ax.set_theta_zero_location("N")
    ax.set_theta_direction(-1 if meta["rotazione"] == "CW" else 1)
    ax.set_title(f"{variable} in funzione dell'angolo — {path.stem}\n{meta['esperimento']} | {meta['rotazione']}", pad=20)
    fig.colorbar(scatter, ax=ax, pad=.1, label=variable)
    fig.tight_layout()
    fig.savefig(dest, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return True


def fixed_angle(path: Path) -> bool:
    """True for standard exports whose measured Degree stays at one value."""
    try:
        df = read_csv(path)
    except Exception:
        return False
    if "Degree" not in df or not re.search(r"\bFIX(?:ED)?\b", path.stem, re.I):
        return False
    degree = numeric(df, "Degree").dropna()
    return len(degree) > 0 and degree.nunique() == 1


def comparison_root(path: Path, data_dir: Path) -> Path:
    # The folder named "fisso" is a setup subfolder; compare within its experiment.
    if path.parent.name.casefold() == "fisso" and path.parent.parent != data_dir:
        return path.parent.parent
    return path.parent


def elapsed_fraction(df: pd.DataFrame) -> np.ndarray:
    """Return 0..1 elapsed-time coordinates when available, otherwise row progress."""
    column = "ora" if "ora" in df else "sampling time" if "sampling time" in df else None
    if column:
        values = pd.to_timedelta(df[column].astype(str), errors="coerce").dt.total_seconds().to_numpy()
        valid = np.isfinite(values)
        if valid.sum() > 1:
            values = np.where(valid, values, np.nan)
            values = pd.Series(values).interpolate(limit_direction="both").to_numpy()
            span = values[-1] - values[0]
            if span > 0:
                return (values - values[0]) / span
    if len(df) < 2:
        return np.zeros(len(df))
    return np.linspace(0, 1, len(df))


def normalized_profile(df: pd.DataFrame, column: str, grid: np.ndarray) -> np.ndarray:
    y = numeric(df, column).to_numpy()
    x = elapsed_fraction(df)
    valid = np.isfinite(x) & np.isfinite(y)
    if valid.sum() < 2:
        return np.full_like(grid, np.nan, dtype=float)
    x, y = x[valid], y[valid]
    order = np.argsort(x)
    x, y = x[order], y[order]
    unique_x, unique_idx = np.unique(x, return_index=True)
    return np.interp(grid, unique_x, y[unique_idx], left=np.nan, right=np.nan)


def source_from_name(path: Path) -> str | None:
    match = re.search(r"S\s*=\s*(ON|OFF)", path.stem, re.I)
    return match.group(1).upper() if match else None


def compare_non_rotanti(data_dir: Path, reports_dir: Path) -> None:
    """Compare each non-rotating sensor stream with fixed-angle streams in its experiment."""
    out = reports_dir / "confronti_sensori_non_rotanti"
    out.mkdir(exist_ok=True)
    grid = np.linspace(0, 1, 101)
    rows, unmatched = [], []
    csvs = sorted(p for p in data_dir.rglob("*") if p.is_file() and p.suffix.lower() == ".csv")
    fixed_standards = {}
    for path in csvs:
        if path.stem.lower().endswith("_old"):
            continue
        if fixed_angle(path):
            fixed_standards[path] = read_csv(path)
    for non_rotante_path in csvs:
        try:
            non_rotante = read_csv(non_rotante_path)
        except Exception:
            continue
        if "Degree" in non_rotante.columns or not ({"PM2.5", "PM10"} & set(non_rotante.columns)):
            continue
        root = comparison_root(non_rotante_path, data_dir)
        source = source_from_name(non_rotante_path)
        candidates = [p for p in fixed_standards if p != non_rotante_path and p.is_relative_to(root)]
        if source:
            candidates = [p for p in candidates if source_from_name(p) == source]
        if not candidates:
            unmatched.append({"non_rotante": non_rotante_path.relative_to(data_dir).as_posix(),
                              "esperimento": root.relative_to(data_dir).as_posix(),
                              "sorgente": source or "non indicata",
                              "motivo": "nessun CSV standard a Degree costante compatibile trovato nello stesso esperimento"})
            continue
        standards = [(p, fixed_standards[p]) for p in candidates]
        safe = re.sub(r"[^A-Za-z0-9_-]+", "_", f"{root.name}_{non_rotante_path.stem}").strip("_")
        profiles = {}
        for metric in ["PM2.5", "PM10"]:
            profiles[metric] = np.vstack([normalized_profile(df, metric, grid) for _, df in standards])
        fig, axes = plt.subplots(2, 1, figsize=(11, 8), sharex=True)
        for ax, metric in zip(axes, ["PM2.5", "PM10"]):
            reference = profiles[metric]
            mean_ref = np.nanmean(reference, axis=0)
            if len(standards) > 1:
                ax.fill_between(grid * 100, np.nanmin(reference, axis=0), np.nanmax(reference, axis=0),
                                color="#4472C4", alpha=.16, label="Intervallo dei normali fissi")
            ax.plot(grid * 100, mean_ref, color="#4472C4", linewidth=2, label="Media dei normali fissi")
            non_rotante_profile = normalized_profile(non_rotante, metric, grid)
            ax.plot(grid * 100, non_rotante_profile, color="#ED7D31", linewidth=1.8, label="Sensore non rotante")
            ax.set_ylabel(metric)
            ax.grid(True, alpha=.25)
            ax.legend(loc="best")
        axes[-1].set_xlabel("Avanzamento relativo della prova (%)")
        axes[0].set_title(f"Sensore non rotante / Degree costante\n{non_rotante_path.name} — {root.name}")
        fig.tight_layout()
        fig.savefig(out / f"{safe}.png", dpi=160, bbox_inches="tight")
        plt.close(fig)
        std_means = {m: np.nanmean([numeric(df, m).mean() for _, df in standards]) for m in ["PM1", "PM2.5", "PM4", "PM10"]}
        non_rotante_means = {m: numeric(non_rotante, m).mean() for m in ["PM1", "PM2.5", "PM4", "PM10"]}
        rows.append({"esperimento": root.relative_to(data_dir).as_posix(),
                     "non_rotante": non_rotante_path.relative_to(data_dir).as_posix(),
                     "sorgente": source or "non indicata", "normali_fissi": "; ".join(p.name for p, _ in standards),
                     "numero_normali": len(standards),
                     **{f"{m}_media_non_rotante": non_rotante_means[m] for m in non_rotante_means},
                     **{f"{m}_media_normali_fissi": std_means[m] for m in std_means},
                     **{f"{m}_delta_pct": (non_rotante_means[m] / std_means[m] - 1) * 100
                        if pd.notna(non_rotante_means[m]) and pd.notna(std_means[m]) and std_means[m] != 0 else np.nan
                        for m in non_rotante_means},
                     "grafico": f"{safe}.png"})
    pd.DataFrame(rows).to_csv(out / "riepilogo_confronti.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(unmatched).to_csv(out / "sensori_non_rotanti_senza_abbinamento.csv", index=False, encoding="utf-8-sig")
    print(f"Confronti sensore non rotante / Degree fisso: {len(rows)} | senza abbinamento: {len(unmatched)}")


def analyze(data_dir: Path, reports_dir: Path, polar_variable: str | None = None) -> None:
    if polar_variable is not None and polar_variable not in POLAR_VARIABLES:
        raise ValueError(f"Variabile polare non valida: {polar_variable}. Scegli tra {', '.join(POLAR_VARIABLES)}")
    data_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)
    time_dir = reports_dir / "serie_temporali"
    time_dir.mkdir(exist_ok=True)
    polar_dir = reports_dir / f"polari_{polar_variable}" if polar_variable else None
    if polar_dir:
        polar_dir.mkdir(exist_ok=True)
    files = sorted(p for p in data_dir.rglob("*") if p.is_file() and p.suffix.lower() == ".csv")
    rows, errors = [], []
    for i, path in enumerate(files, 1):
        meta = metadata(path)
        try:
            df = read_csv(path)
            missing = [c for c in EXPECTED if c not in df.columns]
            safe = f"{path.parent.name}__{path.stem}".replace(" ", "_")
            save_timeseries(df, path, time_dir / f"{safe}.png", meta)
            has_polar = save_polar(df, path, polar_dir / f"{safe}_polar.png", meta, polar_variable) if polar_dir else False
            record = {**meta, "percorso_relativo": path.relative_to(data_dir).as_posix(),
                      "righe": len(df), "colonne_mancanti": "; ".join(missing),
                      f"grafico_polare_{polar_variable or 'non_richiesto'}": has_polar}
            for col in [*POLLUTANTS, "VOC", "NOX", "RH", "T"]:
                vals = numeric(df, col)
                record[f"{col}_media"] = vals.mean() if not vals.empty else np.nan
                record[f"{col}_mediana"] = vals.median() if not vals.empty else np.nan
            rows.append(record)
            print(f"[{i}/{len(files)}] {path.relative_to(data_dir)}")
        except Exception as exc:
            errors.append({"file": str(path.relative_to(data_dir)), "errore": str(exc)})
    summary = pd.DataFrame(rows)
    summary.to_csv(reports_dir / "riepilogo_file.csv", index=False, encoding="utf-8-sig")
    if not summary.empty:
        polar_col = f"grafico_polare_{polar_variable or 'non_richiesto'}"
        summary.groupby("esperimento", dropna=False).agg(
            file=("file", "count"), righe_totali=("righe", "sum"),
            PM10_media=("PM10_media", "mean"), PM2_5_media=("PM2.5_media", "mean"),
            VOC_media=("VOC_media", "mean"), NOX_media=("NOX_media", "mean"),
            grafici_polari=(polar_col, "sum")
        ).reset_index().to_csv(reports_dir / "riepilogo_esperimenti.csv", index=False, encoding="utf-8-sig")
        for metric, label in [("PM10_media", "PM10"), ("PM2.5_media", "PM2.5"), ("VOC_media", "VOC"), ("NOX_media", "NOX")]:
            grouped = summary.dropna(subset=[metric]).groupby(["sorgente", "velocita"], dropna=False)[metric].mean().reset_index()
            if grouped.empty:
                continue
            fig, ax = plt.subplots(figsize=(10, 5))
            grouped.pivot(index="velocita", columns="sorgente", values=metric).plot(kind="bar", ax=ax)
            ax.set_title(f"{label}: media delle medie per condizione")
            ax.set_ylabel(label)
            ax.set_xlabel("Velocità dichiarata nel nome file")
            ax.grid(axis="y", alpha=.25)
            fig.tight_layout()
            fig.savefig(reports_dir / f"confronto_{label.replace('.', '_')}.png", dpi=160, bbox_inches="tight")
            plt.close(fig)
    pd.DataFrame(errors, columns=["file", "errore"]).to_csv(
        reports_dir / "errori.csv", index=False, encoding="utf-8-sig")
    compare_non_rotanti(data_dir, reports_dir)
    print(f"CSV: {len(files)} | elaborati: {len(rows)} | errori: {len(errors)} | report: {reports_dir}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DATA)
    parser.add_argument("--output", type=Path, default=REPORTS)
    parser.add_argument("--polar-variable", choices=POLAR_VARIABLES, default=None,
                        help="Variabile da rappresentare radialmente; se omessa i grafici polari non vengono generati.")
    args = parser.parse_args()
    analyze(args.data, args.output, args.polar_variable)

