"""Shared functions for the revision (R2) analyses.

The data loading, correlation filter, feature rescue, group-trend model and
leave-one-subject-out pipeline are copied unchanged from
voice_isolation_analysis.ipynb, so that every new analysis uses the same
definitions as the published results.
"""
import re
import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.stats.multitest import multipletests
from sklearn.ensemble import RandomForestRegressor, ExtraTreesRegressor
from sklearn.svm import SVR
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import r2_score, mean_squared_error, mean_absolute_error
from sklearn.base import clone
from xgboost import XGBRegressor

RANDOM_SEED = 42
CORRELATION_THRESHOLD = 0.8
RESCUED_FEATURES = ['HNRdBACF_sma3nz_amean', 'MeanUnvoicedSegmentLength']
EXCLUDE = ("filename", "filename_AsWritten", "subject_ID", "file", "mel_plot_path",
           "mel_spec_mean", "mel_spec_std", "mel_spec_max", "mel_spec_min")
# Participants by crew (crew 1: June mission, crew 2: July mission)
CREW = {'AA01': 1, 'AA02': 1, 'AA03': 1, 'AA04': 1,
        'AA05': 2, 'AA06': 2, 'AA07': 2, 'AA08': 2, 'AA09': 2}


# ---------------------------------------------------------------- data
def extract_date(filename):
    m = re.match(r'^(\d{1,2})\.(\d{2})', str(filename))
    return (int(m.group(1)), int(m.group(2))) if m else None


def load(path, year=2024):
    """Load the feature table; add day (notebook definition) and mission_day."""
    df = pd.read_csv(path)
    d = df['filename'].apply(extract_date)
    df['_date'] = pd.to_datetime([f'{x[0]:02d}-{x[1]:02d}-{year}' for x in d], format='%d-%m-%Y')
    df = df.sort_values(['subject_ID', '_date']).reset_index(drop=True)
    # notebook definition: days since the participant's first recording, first = 1
    df['day'] = (df['_date'] - df.groupby('subject_ID')['_date'].transform('min')).dt.days + 1
    # revision definition: days since the start of the participant's mission, first = 1
    df['crew'] = df['subject_ID'].map(CREW)
    df['mission_day'] = (df['_date'] - df.groupby('crew')['_date'].transform('min')).dt.days + 1
    # participants are shown as 1 to 9, in the same order as the main notebook
    df['participant'] = df['subject_ID'].map({s: i + 1 for i, s in enumerate(sorted(df['subject_ID'].unique()))})
    return df


def trends_with_refit(df, features, covariates=()):
    """Group trends; FDR-significant models that did not converge are refitted
    with the alternative optimisers and the BH correction is recomputed."""
    t = group_trends(df, features, covariates=covariates)
    t['refit'] = False
    for i, r in t.iterrows():
        if (not r.converged) and r.q < 0.05:
            rr = converged_refit(df[['subject_ID', 'day', r.feature, *covariates]].dropna(), r.feature, covariates=covariates)
            if rr:
                t.loc[i, ['slope', 'se', 'ci_low', 'ci_high', 'p', 'converged', 'refit']] = [rr['slope'], rr['se'], rr['ci_low'], rr['ci_high'], rr['p'], True, True]
    t['q'] = multipletests(t['p'].values, method='fdr_bh')[1]
    return t


def initial_features(df):
    cand = [c for c in df.columns if c not in EXCLUDE and c not in
            ('day', 'mission_day', 'crew', '_date', 'participant')]
    return [c for c in cand if pd.api.types.is_numeric_dtype(df[c])]


# ---------------------------------------------------------------- filter
def remove_correlated_canonical(df, features, threshold=CORRELATION_THRESHOLD):
    """Greedy correlation filter, identical to the notebook (cell 11)."""
    if threshold >= 1.0:
        return list(features)
    abs_corr = df[features].corr().abs()
    to_remove = set()
    for i in range(len(features)):
        if features[i] in to_remove:
            continue
        for j in range(i + 1, len(features)):
            if features[j] in to_remove:
                continue
            if abs_corr.iloc[i, j] > threshold:
                to_remove.add(features[j])
    return [f for f in features if f not in to_remove]


def audit_removed(df, features, threshold=CORRELATION_THRESHOLD):
    """For each removed feature, the retained feature that removed it and |r|."""
    abs_corr = df[features].corr()
    removed, rows = set(), []
    for i in range(len(features)):
        if features[i] in removed:
            continue
        for j in range(i + 1, len(features)):
            if features[j] in removed:
                continue
            r = abs_corr.iloc[i, j]
            if abs(r) > threshold:
                removed.add(features[j])
                rows.append({'removed': features[j], 'retained_partner': features[i], 'r': r})
    return pd.DataFrame(rows)


def analysis_features(df):
    init = initial_features(df)
    kept = remove_correlated_canonical(df, init)
    for feat in RESCUED_FEATURES:
        if feat in init and feat not in kept:
            idx = init.index(feat)
            pos = next((k for k, f in enumerate(kept) if init.index(f) > idx), len(kept))
            kept.insert(pos, feat)
    return init, kept


# ---------------------------------------------------------------- trends
def fit_day_model(data, feature, day_col='day', covariates=(), method=None):
    """Random-intercept model, notebook specification (cell 15), optional covariates."""
    rhs = ' + '.join([day_col] + list(covariates))
    model = sm.MixedLM.from_formula(f'Q("{feature}") ~ {rhs}', groups=data['subject_ID'], data=data)
    res = model.fit(disp=False) if method is None else model.fit(disp=False, method=method)
    slope, se = res.fe_params[day_col], res.bse_fe[day_col]
    return {'feature': feature, 'n': len(data), 'slope': slope, 'se': se,
            'ci_low': slope - 1.96 * se, 'ci_high': slope + 1.96 * se,
            'p': res.pvalues[day_col], 'converged': bool(res.converged)}


def group_trends(df, features, day_col='day', covariates=()):
    rows = []
    for f in features:
        data = df[['subject_ID', day_col, f, *covariates]].dropna()
        if len(data) >= 10:
            rows.append(fit_day_model(data, f, day_col, covariates))
    out = pd.DataFrame(rows)
    out['q'] = multipletests(out['p'].values, method='fdr_bh')[1]
    return out


def converged_refit(data, feature, day_col='day', covariates=()):
    """Optimisers used in the published sensitivity refit (Section 2.4); as in the
    main notebook, the most conservative converged p-value is kept."""
    fits = [fit_day_model(data, feature, day_col, covariates, method=m) for m in ('powell', 'nm', 'cg')]
    fits = [r for r in fits if r['converged']]
    return max(fits, key=lambda r: r['p']) if fits else None


# ---------------------------------------------------------------- prediction
def base_models():
    s = RANDOM_SEED
    return {
        'SVR (RBF)': SVR(kernel='rbf', C=1.0, epsilon=0.1),
        'Random Forest': RandomForestRegressor(n_estimators=100, max_depth=5, min_samples_leaf=3, random_state=s),
        'Extra Trees': ExtraTreesRegressor(n_estimators=100, max_depth=5, min_samples_leaf=3, random_state=s),
        'XGBoost': XGBRegressor(n_estimators=100, max_depth=3, learning_rate=0.1, min_child_weight=3,
                                subsample=0.8, colsample_bytree=0.8, random_state=s, verbosity=0),
    }


def cv_predict(X_df, y, folds, model, return_models=False):
    """Out-of-fold predictions; filter and scaling fitted on each training partition only."""
    pred = np.zeros(len(y), dtype=float)
    fitted = []
    for fold in np.unique(folds):
        te = folds == fold
        tr = ~te
        Xtr = X_df[tr]
        sel = remove_correlated_canonical(Xtr, Xtr.columns.tolist())
        sc = StandardScaler().fit(Xtr[sel].values)
        m = clone(model).fit(sc.transform(Xtr[sel].values), y[tr])
        pred[te] = m.predict(sc.transform(X_df[te][sel].values))
        if return_models:
            fitted.append((fold, sel, sc, m))
    return (pred, fitted) if return_models else pred


def pooled(y, pred):
    return {'r2': r2_score(y, pred), 'mae': mean_absolute_error(y, pred),
            'rmse': float(np.sqrt(mean_squared_error(y, pred)))}


# ---------------------------------------------------------------- labels
_LLD = [('F0semitoneFrom27.5Hz', 'F0'), ('jitterLocal', 'Jitter'), ('shimmerLocaldB', 'Shimmer'),
        ('HNRdBACF', 'HNR'), ('logRelF0-H1-H2', 'H1-H2'), ('logRelF0-H1-A3', 'H1-A3'),
        ('F1frequency', 'F1 frequency'), ('F1bandwidth', 'F1 bandwidth'), ('F1amplitudeLogRelF0', 'F1 amplitude'),
        ('F2frequency', 'F2 frequency'), ('F2bandwidth', 'F2 bandwidth'), ('F2amplitudeLogRelF0', 'F2 amplitude'),
        ('F3frequency', 'F3 frequency'), ('F3bandwidth', 'F3 bandwidth'), ('F3amplitudeLogRelF0', 'F3 amplitude'),
        ('loudness', 'Loudness'), ('alphaRatio', 'Alpha ratio'), ('hammarbergIndex', 'Hammarberg index'),
        ('slopeV0-500', 'Spectral slope 0-500 Hz (voiced)'), ('slopeV500-1500', 'Spectral slope 500-1500 Hz (voiced)'),
        ('slopeUV0-500', 'Spectral slope 0-500 Hz (unvoiced)'), ('slopeUV500-1500', 'Spectral slope 500-1500 Hz (unvoiced)'),
        ('spectralFlux', 'Spectral flux'), ('mfcc1', 'MFCC 1'), ('mfcc2', 'MFCC 2'), ('mfcc3', 'MFCC 3'), ('mfcc4', 'MFCC 4')]
_FUN = {'amean': 'mean', 'stddevNorm': 'variability', 'percentile20.0': '20th percentile',
        'percentile50.0': 'median', 'percentile80.0': '80th percentile', 'pctlrange0-2': 'range',
        'meanRisingSlope': 'mean rising slope', 'stddevRisingSlope': 'rising slope variability',
        'meanFallingSlope': 'mean falling slope', 'stddevFallingSlope': 'falling slope variability'}
_OTHER = {'loudnessPeaksPerSec': 'Loudness peaks per second', 'VoicedSegmentsPerSec': 'Voiced segments per second',
          'MeanVoicedSegmentLengthSec': 'Mean voiced segment length', 'StddevVoicedSegmentLengthSec': 'Voiced segment length SD',
          'MeanUnvoicedSegmentLength': 'Mean unvoiced segment length', 'StddevUnvoicedSegmentLength': 'Unvoiced segment length SD',
          'equivalentSoundLevel_dBp': 'Equivalent sound level'}


def readable(name):
    """Plain-language label for an eGeMAPS functional name."""
    if name in _OTHER:
        return _OTHER[name]
    lld, _, fun = name.partition('_sma3')
    fun = fun.lstrip('nz_').lstrip('_')
    region = ''
    for suffix, word in (('UV', ' (unvoiced)'), ('V', ' (voiced)')):
        base = lld[:-len(suffix)]
        if lld.endswith(suffix) and any(base == k for k, _ in _LLD):
            lld, region = base, word
            break
    label = dict(_LLD).get(lld, lld)
    return f'{label}{region} {_FUN.get(fun, fun)}'
