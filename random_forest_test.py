import os
from datetime import datetime
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, roc_auc_score
from sklearn.inspection import permutation_importance
import matplotlib.pyplot as plt

def load_data(main_dir, potato_files, nonpotato_files):
    """Load parquet files and assign binary labels."""
    dfs = []
    for fname, label in [(f, 1) for f in potato_files] + [(f, 0) for f in nonpotato_files]:
        path = os.path.join(main_dir, f"{fname}.parquet")
        df = pd.read_parquet(path)
        df['label'] = label
        dfs.append(df)
    return pd.concat(dfs, ignore_index=True)

def split_data(data, test_size=0.2, val_size=0.1, random_state=42):
    """Stratified split into train, validation, test."""
    X = data.drop(columns=['label'])
    y = data['label']
    X_trainval, X_test, y_trainval, y_test = train_test_split(
        X, y, test_size=test_size, stratify=y, random_state=random_state)
    val_rel = val_size / (1 - test_size)
    X_train, X_val, y_train, y_val = train_test_split(
        X_trainval, y_trainval, test_size=val_rel, stratify=y_trainval, random_state=random_state)
    return X_train, X_val, X_test, y_train, y_val, y_test

def train_random_forest(X_train, y_train, **rf_kwargs):
    """Fit RF with provided kwargs."""
    model = RandomForestClassifier(random_state=42, **rf_kwargs)
    model.fit(X_train, y_train)
    return model

def evaluate_model(model, X, y, out_dir, prefix):
    """Save classification report + ROC AUC to disk."""
    y_pred = model.predict(X)
    y_proba = model.predict_proba(X)[:, 1]
    report = classification_report(y, y_pred)
    auc = roc_auc_score(y, y_proba)
    with open(os.path.join(out_dir, f"{prefix}_report.txt"), 'w') as f:
        f.write(report)
        f.write(f"\nROC AUC: {auc:.4f}\n")
    return report, auc

def plot_feature_importance(model, X_train, out_dir):
    """Bar plot of tree-based feature importances."""
    importances = model.feature_importances_
    feats = X_train.columns
    idx = importances.argsort()[::-1]
    plt.figure()
    plt.title("Feature Importances")
    plt.bar(range(len(importances)), importances[idx])
    plt.xticks(range(len(importances)), feats[idx], rotation=90)
    plt.tight_layout()
    plt.savefig(os.path.join(out_dir, "feature_importance.png"))
    plt.close()

def plot_permutation_importance(model, X_val, y_val, out_dir, n_repeats=10):
    """Boxplot of permutation importances on validation set."""
    result = permutation_importance(model, X_val, y_val, n_repeats=n_repeats, random_state=42)
    sorted_idx = result.importances_mean.argsort()[::-1]
    plt.figure()
    plt.title("Permutation Importances (Validation)")
    plt.boxplot(result.importances[sorted_idx].T, vert=False, labels=X_val.columns[sorted_idx])
    plt.tight_layout()
    plt.savefig(os.path.join(out_dir, "permutation_importance.png"))
    plt.close()

def run_experiment(main_dir, potato_list, nonpotato_list, experiment_root="experiments"):
    """Orchestrate data loading, training, evaluation and plotting."""
    today = datetime.now().strftime("%Y%m%d")
    exp_name = f"{today}_random_forest"
    out_dir = os.path.join(experiment_root, exp_name)
    os.makedirs(out_dir, exist_ok=True)

    data = load_data(main_dir, potato_list, nonpotato_list)
    X_train, X_val, X_test, y_train, y_val, y_test = split_data(data)
    model = train_random_forest(X_train, y_train, n_jobs=-1)

    evaluate_model(model, X_train, y_train, out_dir, "train")
    evaluate_model(model, X_val,   y_val,   out_dir, "val")
    evaluate_model(model, X_test,  y_test,  out_dir, "test")

    plot_feature_importance(model, X_train, out_dir)
    plot_permutation_importance(model, X_val, y_val, out_dir)

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(
        description="Run RF experiment on pixel-wise dataset"
    )
    # Positional for the directory
    parser.add_argument(
        "main_dir",
        help="Path to directory of parquet files, e.g. E:\\early_crop\\common_res\\parquet"
    )
    # Positional list of potato file basenames (no .parquet)
    parser.add_argument(
        "potato",
        nargs="+",
        help="List of potato file basenames, e.g. 63_255 111_2557 5_254 97_253 121_253"
    )
    # Positional list of non-potato basenames
    parser.add_argument(
        "nonpotato",
        nargs="+",
        help="List of non-potato file basenames, e.g. 2_151 98_3017 102_108"
    )
    args = parser.parse_args()
    run_experiment(args.main_dir, args.potato, args.nonpotato)
