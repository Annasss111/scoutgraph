"""Contrôle des écarts de juin 2016 avec les valeurs de juin 2018 (règles : PROTOCOLE.md)."""
import json

import numpy as np
import pandas as pd
from scipy.stats import rankdata

from lot3.common import mongo_db
from lot4.dataset import JUIN_2016, JUIN_2018, SAISON, construire
from lot4.model import MODELES, RESULTATS, TIRAGES, ajouter_ecarts, hors_echantillon

BLEU, ORANGE, ENCRE, GRIS, GRILLE = "#257de0", "#f47230", "#191919", "#666666", "#e6e6e6"


def spearman(a, b):
    return np.corrcoef(rankdata(a), rankdata(b))[0, 1]


def ic(valeurs):
    return tuple(np.percentile(valeurs, [2.5, 97.5]))


def controle(evolution, ecart, sous, ecart_ref, sous_ref, graine=42):
    """Spearman et évolution médiane, pour le modèle final et pour M0, sur les mêmes tirages."""
    e = [np.asarray(v, dtype=float) for v in (evolution, ecart, ecart_ref)]
    s, s_ref = np.asarray(sous, dtype=bool), np.asarray(sous_ref, dtype=bool)

    def mesures(i):
        ev, res = e[0][i], {}
        for nom, x, g in (("final", e[1][i], s[i]), ("m0", e[2][i], s_ref[i])):
            res[f"rho_{nom}"] = spearman(x, ev)
            res[f"sous_{nom}"], res[f"autres_{nom}"] = np.median(ev[g]), np.median(ev[~g])
            res[f"diff_{nom}"] = res[f"sous_{nom}"] - res[f"autres_{nom}"]
        res["rho_gain"] = res["rho_final"] - res["rho_m0"]
        return res

    n = len(e[0])
    tirages = pd.DataFrame([mesures(i) for i in np.random.default_rng(graine).integers(0, n, (TIRAGES, n))])
    return {"n": n, "n_sous": int(s.sum()),
            **{k: (v, *ic(tirages[k])) for k, v in mesures(np.arange(n)).items()}}


def regression(df, evolution, ecart, depart, controles=()):
    """Coefficient de l'écart (moindres carrés, IC robuste HC3), à âge, poste, championnat et prix de départ égaux."""
    x = pd.concat([pd.DataFrame({"constante": 1.0, "ecart": df[ecart], "age": df["age"] - df["age"].mean(),
                                 "age2": (df["age"] - df["age"].mean()) ** 2, "depart": np.log(df[depart])}),
                   np.log(df[list(controles)]).add_prefix("log_"),
                   pd.get_dummies(df[["poste", "championnat"]], drop_first=True, dtype=float)], axis=1)
    m, y = x.to_numpy(dtype=float), df[evolution].to_numpy(dtype=float)
    inv = np.linalg.inv(m.T @ m)
    beta = inv @ m.T @ y
    levier = np.einsum("ij,jk,ik->i", m, inv, m)
    r = (y - m @ beta) / (1 - levier)
    es = np.sqrt(np.diag(inv @ (m.T * r ** 2) @ m @ inv))
    return {nom: (beta[i], beta[i] - 1.96 * es[i], beta[i] + 1.96 * es[i])
            for i, nom in enumerate(x.columns) if nom in ("ecart", "depart")}


def evolutions(df):
    df = df.copy()
    df["evo_A"] = np.log(df["valeur_2018"] / df["valeur_2016"])
    df["evo_B"] = np.log(df["valeur_2018"] / df["valeur_ete2016"])
    return df


def pessimiste(df, evo, sous):
    """Sous-évalués sans valeur 2018 : 5e percentile observé ; autres : médiane observée des autres."""
    res, connu = df[evo].copy(), df[evo].notna()
    manque = df["valeur_2018"].isna()
    res[manque & df[sous]] = np.percentile(df.loc[connu, evo], 5)
    res[manque & ~df[sous]] = df.loc[connu & ~df[sous], evo].median()
    return res


def f(t, signe=True):
    s = "+" if signe else ""
    return f"{t[0]:{s}.3f} [{t[1]:{s}.3f} ; {t[2]:{s}.3f}]"


def pct(t):
    return "{:+.0f} % [{:+.0f} ; {:+.0f}]".format(*[(np.exp(v) - 1) * 100 for v in t])


def tableau(titre, r, reg=None, reg0=None):
    lignes = [f"### {titre}", "", f"{r['n']} joueurs, dont {r['n_sous']} sous-évalués (modèle final).", "",
              "| Mesure | Modèle final | M0 (âge et poste) |", "|---|---|---|",
              f"| Spearman écart / évolution | {f(r['rho_final'])} | {f(r['rho_m0'])} |",
              f"| Évolution médiane, sous-évalués | {pct(r['sous_final'])} | {pct(r['sous_m0'])} |",
              f"| Évolution médiane, autres | {pct(r['autres_final'])} | {pct(r['autres_m0'])} |",
              f"| Différence de médianes (log) | {f(r['diff_final'])} | {f(r['diff_m0'])} |"]
    if reg:
        lignes.append(f"| Coefficient de l'écart (régression) | {f(reg['ecart'])} | {f(reg0['ecart'])} |")
        lignes.append(f"| Coefficient de log(valeur de départ) | {f(reg['depart'])} | {f(reg0['depart'])} |")
    return lignes + ["", f"Spearman, modèle final moins M0 : **{f(r['rho_gain'])}**", ""]


def millions(v):
    return "–" if pd.isna(v) else f"{v / 1e6:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def liste(df):
    lignes = ["| Rang | Joueur | Âge | Poste | Club | Valeur 2016 (date) | Estimée | Été 2016 | 2018 |",
              "|---|---|---|---|---|---|---|---|---|"]
    for j in df.itertuples():
        lignes.append(f"| {j.rang} | {j.nom} | {j.age:.1f} | {j.poste} | {j.club} | "
                      f"{millions(j.valeur_2016)} ({j.date_2016:%d/%m/%Y}) | {millions(j.estimee)} | "
                      f"{millions(j.valeur_ete2016)} | {millions(j.valeur_2018)} |")
    return lignes


def figures(df, a, b):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": ENCRE, "axes.labelcolor": GRIS,
                         "xtick.color": GRIS, "ytick.color": GRIS, "axes.edgecolor": GRILLE,
                         "axes.spines.top": False, "axes.spines.right": False, "axes.titleweight": "bold",
                         "axes.titlelocation": "left", "axes.titlesize": 12, "savefig.dpi": 150})

    fig, ax = plt.subplots(figsize=(6.5, 6))
    ax.scatter(df["valeur_2016"] / 1e6, df["estimee"] / 1e6, s=28, color=BLEU, alpha=0.45, edgecolors="white",
               linewidths=0.6)
    lim = [0.08, 150]
    ax.plot(lim, lim, color=GRIS, lw=1.5, ls=(0, (6, 4)))
    ax.annotate("tirets : estimation = valeur réelle", (0.2, 0.085), color=GRIS, fontsize=9)
    ax.set(xscale="log", yscale="log", xlim=lim, ylim=lim, xlabel="Valeur réelle 2016 (M€)",
           ylabel="Valeur estimée hors échantillon (M€)", title="Valeur estimée et valeur réelle")
    for axe in (ax.xaxis, ax.yaxis):
        axe.set_ticks([0.1, 1, 10, 100], ["0,1", "1", "10", "100"])
    ax.grid(color=GRILLE, lw=0.8)
    ax.set_axisbelow(True)
    fig.savefig(RESULTATS / "estimee_reelle.png", bbox_inches="tight")
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.4), sharey=True)
    for ax, evo, titre in zip(axes, ("evo_A", "evo_B"), ("A : depuis la valeur 2016", "B : depuis l'été 2016")):
        d = df[df[evo].notna()]
        for ecart, nom, coul, dx in (("ecart", "Modèle final", BLEU, -0.08), ("ecart_m0", "M0 (âge et poste)", ORANGE, 0.08)):
            q = pd.qcut(d[ecart].rank(method="first"), 5, labels=False)
            med = [(np.exp(d.loc[q == k, evo].median()) - 1) * 100 for k in range(5)]
            ax.plot(np.arange(5) + dx, med, color=coul, lw=2, marker="o", ms=8, mec="white", mew=1.5, label=nom)
        ax.axhline(0, color=GRIS, lw=1)
        ax.set_title(titre)
        ax.set_xticks(range(5), ["1\nsurévalués", "2", "3", "4", "5\nsous-évalués"])
        ax.set_xlabel("Cinquième selon l'écart")
        ax.grid(axis="y", color=GRILLE, lw=0.8)
        ax.set_axisbelow(True)
    axes[0].set_ylabel("Évolution médiane jusqu'en juin 2018 (%)")
    fig.legend(*axes[0].get_legend_handles_labels(), frameon=False, ncol=2, loc="upper center",
               bbox_to_anchor=(0.5, -0.06))
    fig.savefig(RESULTATS / "evolution_par_ecart.png", bbox_inches="tight")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.5, 3))
    for k, (r, lab) in enumerate(((a, "Contrôle A"), (b, "Contrôle B"))):
        for cle, nom, coul, dy in (("rho_final", "Modèle final", BLEU, -0.13), ("rho_m0", "M0 (âge et poste)", ORANGE, 0.13)):
            v, bas, haut = r[cle]
            ax.plot([bas, haut], [k + dy] * 2, color=coul, lw=2, solid_capstyle="round")
            ax.plot(v, k + dy, "o", ms=9, color=coul, mec="white", mew=1.5, label=nom if k == 0 else None)
            ax.annotate(f"{v:+.2f}".replace(".", ","), (haut, k + dy), xytext=(8, 0), textcoords="offset points",
                        va="center", fontsize=9)
    ax.axvline(0, color=GRIS, lw=1)
    ax.set_yticks([0, 1], ["Contrôle A", "Contrôle B"])
    ax.set_ylim(1.5, -0.5)
    ax.set(xlabel="Corrélation de Spearman (IC à 95 %)", title="Écart de 2016 et évolution jusqu'en 2018")
    ax.grid(axis="x", color=GRILLE, lw=0.8)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="upper left", bbox_to_anchor=(1.08, 1))
    fig.savefig(RESULTATS / "spearman.png", bbox_inches="tight")
    plt.close(fig)


def analyser(df, evo, depart, titre):
    d = df[df[evo].notna()]
    r = controle(d[evo], d["ecart"], d["sous_evalue"], d["ecart_m0"], d["sous_evalue_m0"])
    return r, tableau(titre, r, regression(d, evo, "ecart", depart), regression(d, evo, "ecart_m0", depart))


def main():
    db = mongo_db()
    base = construire(db, verbeux=False)
    pv = pd.DataFrame(db.player_value.find({"season": SAISON}, {"_id": 0}))
    if len(pv) != len(base):
        raise SystemExit("player_value ne correspond pas aux données : relancer python -m lot4.model")
    final = pv["version_modele"].iloc[0].rsplit(" v", 1)[0]
    assert final in MODELES
    df = base.merge(pv[["sb_id", "ecart_log", "rang", "sous_evalue", "ecart_log_m0", "rang_m0"]], on="sb_id")
    df = df.rename(columns={"ecart_log": "ecart", "ecart_log_m0": "ecart_m0"})
    df["estimee"] = np.exp(df["ecart"]) * df["valeur_2016"]
    df["sous_evalue_m0"] = df["rang_m0"] <= round(0.2 * len(df))
    df = evolutions(df)

    texte = ["# Contrôle avec juin 2018", "", f"Modèle final : **{final}**. Intervalles à 95 % entre crochets.",
             "Une évolution en log est affichée en % quand elle est suivie de « % ».", ""]
    a, t = analyser(df, "evo_A", "valeur_2016", "A : depuis la valeur 2016 (lien mécanique avec l'écart)")
    texte += t
    b, t = analyser(df, "evo_B", "valeur_ete2016", "B : depuis l'été 2016 (contrôle principal)")
    texte += t

    d = df[df["evo_B"].notna()]
    compl = regression(d, "evo_B", "ecart", "valeur_ete2016", ["valeur_2016"])["ecart"]
    sans_maj = d[d["valeur_ete2016"] == d["valeur_2016"]]
    r = controle(sans_maj["evo_B"], sans_maj["ecart"], sans_maj["sous_evalue"], sans_maj["ecart_m0"],
                 sans_maj["sous_evalue_m0"])
    texte += ["### Complément exploratoire (décidé après lecture des résultats)", "",
              "Régression B avec aussi log(valeur 2016) en contrôle, coefficient de l'écart du modèle final : "
              f"**{f(compl)}**", "",
              f"Joueurs dont la valeur n'a pas changé à l'été ({r['n']}) : Spearman du modèle final "
              f"{f(r['rho_final'])}, M0 {f(r['rho_m0'])}.", ""]

    (RESULTATS / "controle_2018.json").write_text(json.dumps({
        "B": {"joueurs": b["n"], "spearman": b["rho_final"], "gain_m0": b["rho_gain"],
              "mediane_sous_evalues": b["sous_final"], "mediane_autres": b["autres_final"]},
        "sans_mise_a_jour_ete": {"joueurs": r["n"], "spearman": r["rho_final"]}},
        indent=1, default=float), encoding="utf-8")

    texte += ["## Sensibilité : valeurs de 180 jours au plus", ""]
    d = base[[(JUIN_2016 - x).days <= 180 for x in base["date_2016"]]].reset_index(drop=True)
    d = evolutions(ajouter_ecarts(d, hors_echantillon(d, ["M0", final]), final))
    recent = np.array([x is not None and not pd.isna(x) and (JUIN_2018 - x).days <= 180 for x in d["date_2018"]])
    d.loc[~recent, ["evo_A", "evo_B"]] = np.nan
    for evo, dep in (("evo_A", "valeur_2016"), ("evo_B", "valeur_ete2016")):
        texte += analyser(d, evo, dep, f"{evo[-1]}, 180 jours")[1]

    texte += ["## Sensibilité : scénario pessimiste pour les joueurs sans valeur 2018", "",
              f"Sans valeur 2018 : {int(df['valeur_2018'].isna().sum())} joueurs, dont "
              f"{int((df['valeur_2018'].isna() & df['sous_evalue']).sum())} sous-évalués.", ""]
    for evo in ("evo_A", "evo_B"):
        d = df.copy()
        final_p, m0_p = pessimiste(d, evo, "sous_evalue"), pessimiste(d, evo, "sous_evalue_m0")
        if evo == "evo_B":                       # sans valeur d'été, B n'est pas défini
            final_p[d["valeur_ete2016"].isna()] = np.nan
            m0_p[d["valeur_ete2016"].isna()] = np.nan
        ok = final_p.notna()
        # chaque classement reçoit son propre scénario : M0 est donc calculé à part
        r = controle(final_p[ok], d["ecart"][ok], d["sous_evalue"][ok], d["ecart"][ok], d["sous_evalue"][ok])
        r0 = controle(m0_p[ok], d["ecart_m0"][ok], d["sous_evalue_m0"][ok], d["ecart_m0"][ok], d["sous_evalue_m0"][ok])
        texte += [f"### {evo[-1]}, pessimiste", "", f"{r['n']} joueurs.", "",
                  "| Mesure | Modèle final | M0 |", "|---|---|---|",
                  f"| Spearman | {f(r['rho_final'])} | {f(r0['rho_final'])} |",
                  f"| Différence de médianes (log) | {f(r['diff_final'])} | {f(r0['diff_final'])} |", ""]

    texte += ["## Les 20 joueurs les plus sous-évalués", "", "Valeurs en M€.", "",
              *liste(df.sort_values("rang").head(20)), ""]
    (RESULTATS / "controle_2018.md").write_text("\n".join(texte), encoding="utf-8")
    figures(df, a, b)
    print("\n".join(texte))
    return df


if __name__ == "__main__":
    main()
