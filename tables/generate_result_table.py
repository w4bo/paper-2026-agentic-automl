import pandas as pd
import numbers

model = "gemini-3_1"
df = pd.read_csv(f"{model}-results.csv")

columns_to_keep = [
    "Dataset",
    "Best Pipeline",
    "Validation Metric",
    "Best Test-set Score",
    "Baseline",
    "Actual Time",
    "Equivalent Time",
    "LLM Inference Time",
    "ML Training Time",
    "Actual Pipelines",
    "Input Tokens",
    "Output Tokens",
    "Total Tokens",
    "Putative Cost ($)",
    "Problem"
]

df = df[columns_to_keep]

df_class = df[df["Problem"] == "classification"].drop(columns=["Problem"])
df_reg = df[df["Problem"] == "regression"].drop(columns=["Problem"])

def format_value(v):
    if isinstance(v, numbers.Number):
        if isinstance(v, int):
            return str(v)
        return f"{v:.3f}"
    return str(v)

def latex_escape(s):
    s = str(s)
    return (
        s.replace("&", "\\&")
         .replace("%", "\\%")
         .replace("$", "\\$")
         .replace("#", "\\#")
         .replace("_", "\\_")
         .replace("{", "\\{")
         .replace("}", "\\}")
    )

def df_to_latex_rows(df):
    rows = []
    for _, row in df.iterrows():
        values = [latex_escape(format_value(v)) for v in row]
        rows.append(" & ".join(values) + " \\\\")
    return rows

latex = []
latex.append("\\begin{table*}[t]")
latex.append("\\centering")
latex.append("\\small")
latex.append("\\resizebox{\\textwidth}{!}{%")

num_cols = len(df_class.columns)
latex.append("\\begin{tabular}{" + "l" * num_cols + "}")
latex.append("\\hline")

header = " & ".join([latex_escape(c) for c in df_class.columns]) + " \\\\"
latex.append(header)

latex.append("\\hline")

latex.extend(df_to_latex_rows(df_class))

latex.append("\\hline")

latex.extend(df_to_latex_rows(df_reg))

latex.append("\\hline")
latex.append("\\end{tabular}")
latex.append("}")

latex.append("\\caption{Results summary}")
latex.append("\\end{table*}")

with open(f"{model}_result_table.tex", "w") as f:
    f.write("\n".join(latex))