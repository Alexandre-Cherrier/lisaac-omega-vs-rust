# LisaacΩ face à Rust : vérification des benchmarks

Ce dépôt vérifie les affirmations de [`je-tu-il/lisaac-omega-benchmarks`](https://github.com/je-tu-il/lisaac-omega-benchmarks), selon lesquelles LisaacΩ serait jusqu'à 5,2 fois plus rapide que Rust.

## Les deux rapports

| Rapport | Contenu |
|---|---|
| [`rapport/rapport_lisaac_vs_rust.pdf`](rapport/rapport_lisaac_vs_rust.pdf) | Les benchmarks du dépôt, compilés avec le vrai compilateur [LisaacΩ 0.7](https://github.com/lisaac-omega/lisaac), mesurés contre des versions Rust qui font le même travail. Montre que tout le calcul est du C écrit à la main entre backticks. |
| [`rapport/vrais_rapport_lisaac_vs_rust.pdf`](rapport/vrais_rapport_lisaac_vs_rust.pdf) | Les 5 benchmarks comparés à Rust, **réécrits en Lisaac pur** (aucune ligne de C, pas d'intrinsèques, pas de `-ffast-math`), mesurés contre Rust. |

## Résultat principal (Lisaac pur contre Rust, même travail, même nombre de threads)

| Test | Lisaac pur | Rust | Verdict | Annoncé par le dépôt |
|---|---|---|---|---|
| Tri radix, 10M entiers, 8 threads | 72,0 ms | 55,5 ms | Rust ×1,30 | Lisaac ×3,3 |
| CSV, 1M lignes, 8 threads | 33,2 ms | 22,0 ms | Rust ×1,51 | Lisaac ×2 |
| Validation JSON, 35 Mo | 44,6 ms | 47,6 ms | Lisaac ×1,07 | égalité |
| Raytracer Full HD, 8 threads | 17,8 ms | 15,3 ms | Rust ×1,16 | égalité |
| LLM stories15M, 200 tokens | 507 ms | 487 ms | égalité | Lisaac ×5,2 |

Médianes de 15 runs en alternance, AMD Ryzen 7 5800X sous WSL2. Les causes des écarts sont expliquées dans le rapport : une copie imposée par le modèle `-cop` de Lisaac, et des fonctions mathématiques calculées en double précision par sa bibliothèque.

## Contenu

- `lisaac_pur/` : les 5 benchmarks en Lisaac pur (`psort`, `pcsv`, `pjson`, `pray`, `pllama`), plus `outils/pio.li`, qui mesure le coût de la copie de pcsv.
- `verification/rust/` : les versions Rust (`cargo build --release`).
- `verification/sort_ref.cpp` : la référence C++ du tri. `verification/wincompat.h` remplace le chronomètre Windows des benchmarks d'origine sous Linux.
- `verification/gen_data.py` : génère les données de test (graine 42).
- `verification/runall*.py` : les scripts de mesure. `verification/results*`, `verification/hf/` : les résultats bruts (scripts maison et hyperfine).
- `verification/gen_report.py`, `verification/gen_vrai_rapport.py` : les générateurs des rapports (HTML, imprimé en PDF).

## Reproduire

```bash
# Compilateur LisaacΩ
git clone https://github.com/lisaac-omega/lisaac && (cd lisaac/bin && gcc -O2 lisaac.c -o lisaac)
# Un benchmark en Lisaac pur
cd lisaac_pur/psort && ../../lisaac/bin/lisaac psort.li -cop -hyper_boost -cc_option "-march=native" -q && ./psort
# Rust
cd verification/rust && cargo build --release
# Données
python3 verification/gen_data.py data/
```

Les scripts `runall*.py` attendent le dossier de travail utilisé pendant la vérification : les benchmarks d'origine compilés dans `work/b/`, les binaires Rust dans `work/rsbench/`, les données dans `work/data/` et le modèle stories15M dans `work/llama/`. Il faut adapter les chemins en tête de chaque script.

## Licence

Le code de ce dépôt est sous GPL v3, comme LisaacΩ. Les extraits des benchmarks d'origine cités dans les rapports appartiennent à leur auteur.
