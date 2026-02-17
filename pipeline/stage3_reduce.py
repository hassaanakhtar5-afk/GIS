"""
Stage 3 — Normalization & PCA Reduction
==========================================
Cleans → StandardScaler → PCA (90% variance threshold)
Applied identically to Round A and Round B.
"""

import os, sys, pickle, warnings
import numpy as np
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import PCA_VARIANCE

from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA
from sklearn.impute import SimpleImputer


def fit_reduce(X: np.ndarray, label: str):
    X = X.copy()
    X[~np.isfinite(X)] = np.nan
    X = SimpleImputer(strategy="median").fit_transform(X)

    scaler = StandardScaler()
    Xs = scaler.fit_transform(X)

    # Find how many PCs explain PCA_VARIANCE
    n_max = min(20, Xs.shape[1], Xs.shape[0] - 1)
    pca_full = PCA(n_components=n_max, random_state=42).fit(Xs)
    cumvar = np.cumsum(pca_full.explained_variance_ratio_)
    n_keep = max(2, int(np.searchsorted(cumvar, PCA_VARIANCE) + 1))
    n_keep = min(n_keep, n_max)

    pca = PCA(n_components=n_keep, random_state=42)
    Xr  = pca.fit_transform(Xs)

    print(f"  [{label}] {X.shape[1]} features → {n_keep} PCs "
          f"({cumvar[n_keep-1]*100:.1f}% variance)")
    return Xr, scaler, pca


def run(features_A, features_B):
    print("\n── Stage 3: Normalization & PCA ────────────────────────────────")
    rA, scA, pcaA = fit_reduce(features_A, "Round A — satellite only")
    rB, scB, pcaB = fit_reduce(features_B, "Round B — fused")

    os.makedirs("results", exist_ok=True)
    with open("results/pca_objects.pkl", "wb") as f:
        pickle.dump({"scaler_A": scA, "pca_A": pcaA,
                     "scaler_B": scB, "pca_B": pcaB}, f)
    print("  ✅ PCA saved to results/pca_objects.pkl")
    return rA, rB, pcaA, pcaB
