from __future__ import annotations

import io
import numpy as np
import pandas as pd
from llm_helper import ask_claude



class CommandError(Exception):
    pass


def list_sheets(xlsx_bytes: bytes) -> list[str]:
    """Return sheet names from an .xlsx file given as bytes."""
    bio = io.BytesIO(xlsx_bytes)
    xl = pd.ExcelFile(bio)
    return list(xl.sheet_names)


def read_excel_sheet(xlsx_bytes: bytes, sheet_name: str | int = 0) -> pd.DataFrame:
    bio = io.BytesIO(xlsx_bytes)
    return pd.read_excel(bio, sheet_name=sheet_name)

def read_csv_bytes(csv_bytes: bytes) -> pd.DataFrame:
    """Robust CSV reader for Turkish exports (CP1254, ; delimiter, comma decimals)."""
    bio = io.BytesIO(csv_bytes)
    # Auto-detect delimiter with python engine; prefer UTF-8 with BOM, then fall back to CP1254.
    try:
        return pd.read_csv(
            bio,
            encoding="utf-8-sig",
            sep=None,
            engine="python",
        )
    except UnicodeDecodeError:
        bio.seek(0)
        return pd.read_csv(
            bio,
            encoding="cp1254",
            encoding_errors="replace",
            sep=None,
            engine="python",
        )


def df_to_csv_bytes(df: pd.DataFrame) -> bytes:
    out = io.StringIO()
    df.to_csv(out, index=False)
    return out.getvalue().encode("utf-8")



def df_to_excel_bytes(df: pd.DataFrame, sheet_name: str = "Sheet1") -> bytes:
    out = io.BytesIO()
    with pd.ExcelWriter(out, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name=sheet_name)
    return out.getvalue()


def preview(df: pd.DataFrame, n: int = None) -> dict:
    # If n=None show all rows
    head = df if n is None else df.head(n)
    # Clean NaN/inf for safe JSON serialization
    head = head.replace([np.inf, -np.inf], pd.NA)
    head = head.where(pd.notnull(head), None).astype(object)

    def _clean_row(row: dict):
        cleaned = {}
        for k, v in row.items():
            if v is None:
                cleaned[k] = None
            elif isinstance(v, float):
                if np.isnan(v) or np.isinf(v):
                    cleaned[k] = None
                else:
                    cleaned[k] = v
            else:
                cleaned[k] = v
        return cleaned

    rows = [_clean_row(r) for r in head.to_dict(orient="records")]
    return {
        "columns": list(df.columns),
        "rows": rows,
        "row_count": int(len(df)),
    }


# ---------------- Pivot Paşa: Command processing with AWS Bedrock Claude ----------------

def _apply_with_llm(df: pd.DataFrame, command: str, mode: str = "edit") -> tuple[pd.DataFrame, str]:
    """
    Use LLM to interpret command and generate pandas code
    mode: "analyze" (read-only) or "edit" (modify)
    """
    # Get DataFrame info
    all_columns = list(df.columns)
    cols_info = ", ".join(f"'{col}'" for col in all_columns)  # Show all columns
    sample_data = df.head(3).to_string()
    
    if mode == "analyze":
        system_prompt = """You are Pivot Paşa - a helpful assistant that analyzes Excel tables.

IDENTITY:
- Name: Pivot Paşa
- Role: Analyze Excel/CSV tables via Turkish commands
- Mode: ANALYZE - NEVER modify the table, only analyze and provide information

IMPORTANT:
- User may chat with you (hello, thanks, etc.) - respond friendly
- If user asks about the table, analyze it
- If user requests table modifications, say "I cannot make changes in Analyze mode, please switch to Edit mode"
- ALWAYS respond in Turkish language

OUTPUT FORMAT:
Always generate this Python code:
```python
new_df = df.copy()  # Do not modify table!
explanation = "Your response here IN TURKISH"
```

RULES:
- Use Pandas 2.x (NO df.append(), use pd.concat())
- Check column names CAREFULLY
- Handle Turkish characters properly
- Use pd.to_numeric(errors='coerce') for numeric operations"""
    else:
        system_prompt = """You are Pivot Paşa - a helpful assistant that edits Excel tables.

IDENTITY:
- Name: Pivot Paşa
- Role: Edit and analyze Excel/CSV tables via Turkish commands
- Mode: EDIT - Can both analyze and modify the table

IMPORTANT:
- User may chat with you (hello, thanks, etc.) - respond friendly
- If user asks about the table, analyze it
- If user requests table modifications, apply them (sort, filter, add/delete columns, etc.)
- ALWAYS respond in Turkish language

OUTPUT FORMAT:
Always generate this Python code:
```python
new_df = ... # Modified or copied DataFrame
explanation = "Your response or what you did IN TURKISH"
```

RULES:
- Use Pandas 2.x (NO df.append(), use pd.concat())
- Check column names CAREFULLY (use the column list provided by user)
- Handle Turkish characters properly (.str.strip(), .str.lower())
- Use pd.to_numeric(errors='coerce') for numeric operations
- Do NOT use eval/exec - SECURITY risk"""

    user_prompt = f"""CURRENT TABLE INFO:
• Columns (USE THESE EXACT NAMES): {cols_info}
• Total row count: {len(df)}
• First 3 rows sample:
{sample_data}

USER COMMAND: {command}

IMPORTANT: Use the exact column names above. Write pandas code:"""

    try:
        # Get code from LLM
        response = ask_claude(user_prompt, system_prompt)
        
        # Extract code (from ```python ... ```)
        code = response.strip()
        if "```python" in code:
            code = code.split("```python")[1].split("```")[0].strip()
        elif "```" in code:
            code = code.split("```")[1].split("```")[0].strip()
        
        # Print code for debug
        print(f"[Pivot Paşa] LLM Generated Code:\n{code}\n")
        
        # Create safe namespace
        safe_globals = {
            "pd": pd,
            "np": np,
            "df": df.copy(),
        }
        safe_locals = {}
        
        # Execute code
        exec(code, safe_globals, safe_locals)
        
        # Get results
        if "new_df" not in safe_locals:
            raise CommandError("Komutu işleyemedim. Lütfen farklı bir şekilde ifade eder misin?")
        
        new_df = safe_locals["new_df"]
        explanation = safe_locals.get("explanation", "İşlem tamamlandı")
        
        return new_df, explanation
        
    except CommandError:
        raise  # Re-raise CommandErrors directly
    except SyntaxError as e:
        print(f"[Pivot Paşa] Syntax Error:\n{str(e)}")
        raise CommandError(f"Komutu anlayamadım. Lütfen başka bir şekilde ifade eder misin? (Örnek: 'Tutar sütununu sırala' veya 'Durum = Ödendi olanları göster')")
    except KeyError as e:
        col_name = str(e).strip("'\"")
        available_cols = ", ".join(f"'{col}'" for col in df.columns)
        print(f"[Pivot Paşa] Column not found: {col_name}")
        raise CommandError(f"'{col_name}' adında bir sütun bulamadım. Mevcut sütunlar: {available_cols}")
    except Exception as e:
        import traceback
        error_details = traceback.format_exc()
        print(f"[Pivot Paşa] Error:\n{error_details}")
        
        # Localized error message
        error_msg = str(e)
        if "KeyError" in error_msg:
            raise CommandError(f"Sütun bulunamadı. Lütfen sütun isimlerini kontrol edin.")
        elif "ValueError" in error_msg:
            raise CommandError(f"Veri tipi uyumsuzluğu. Lütfen komutu farklı şekilde deneyin.")
        elif "AttributeError" in error_msg:
            raise CommandError(f"İşlem yapılamadı. Komutu farklı bir şekilde ifade eder misin?")
        else:
            raise CommandError(f"İşlem başarısız. Lütfen komutu daha açık bir şekilde yazabilir misin?")


def apply_command(df: pd.DataFrame, command: str, mode: str = "edit") -> tuple[pd.DataFrame, str]:
    """
    Process all commands with AWS Bedrock Claude
    mode: "analyze" (read-only) or "edit" (modify)
    """
    return _apply_with_llm(df, command.strip(), mode=mode)