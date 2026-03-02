import marimo

__generated_with = "0.20.2"
app = marimo.App(width="full", sql_output="polars")


@app.cell
def _():
    import marimo as mo
    import duckdb
    import polars as pl
    from io import BytesIO

    block_output = None

    # Allow multiple files
    f = mo.ui.file(
        kind="area",
        filetypes=[".csv"],
        multiple=True,
        label="## Drag and drop files here, or click to open file browser",
    )
    num_knocks = mo.ui.number(start=None, label="### Doors knocked:")

    step_1_and_2 = mo.md(f"""
    # Step 1 (optional): Enter Number of Doors Knocked
    ### *find this number in the mini-van report*
    {num_knocks}

    <div style="height: 24px;"></div>
    <div style="height: 24px;"></div>


    # Step 2: Upload File
    {f}

    """)
    step_1_and_2
    return BytesIO, duckdb, f, mo, num_knocks, pl


@app.cell
def _(BytesIO, f, pl):
    df = pl.read_csv(BytesIO(f.contents()))
    return (df,)


@app.cell
def _(df, pl):
    stacked_cols = {
        "SurveyQuestionId",
        "SurveyResponseId",
        "Cycle",
        "SurveyQuestionType",
        "SurveyQuestionLongName",
        "SurveyResponseName",
    }

    # Derive index columns dynamically
    index_cols = [c for c in df.columns if c not in stacked_cols]

    # Create stable pivot column: ID + Name
    df_w_cols = df.with_columns(
        (
            pl.col("SurveyQuestionLongName")
            # + "__"
            # + pl.col("SurveyQuestionId").cast(pl.Utf8)
        ).alias("question_col")
    )

    # Pivot
    pivoted = df_w_cols.pivot(
        index=index_cols,
        on="question_col",
        values="SurveyResponseName",
        aggregate_function="first",
        sort_columns=True,  # ensures predictable order
    )

    readable_cols = [
        "Voter File VANID",
        "FirstName",
        "DateCreated",
        "CanvassedBy",
    ] + [c for c in sorted(df_w_cols["question_col"].unique())]
    # readable_cols = ", ".join(f'"{c}"' for c in readable_cols)

    all_convos = pivoted.select(readable_cols)
    return (all_convos,)


@app.cell(hide_code=True)
def _(all_convos, df, mo, num_knocks):
    num_survey_rows = df.height
    num_convo_rows = all_convos.height

    knocks_validation = (
        "❌ No knocks entered above\n"
        if num_knocks.value == 0 or num_knocks.value is None
        else f"✅ **{num_knocks.value} knocks recorded**\n"
    )
    convos_validation = f"✅ **{num_convo_rows} conversation records generated from {num_survey_rows} survey values.**"

    upload_confirmation = mo.md(f"""
    ### {knocks_validation}
    ### {convos_validation}

    <div style="height: 24px;"></div>
    <div style="height: 24px;"></div>

    """)

    upload_confirmation
    return (upload_confirmation,)


@app.cell(hide_code=True)
def _(mo, upload_confirmation):
    upload_confirmation

    mo.md(r"""
    # Step 3 (optional): Select Duplicate Entries to Ignore
    """)
    return


@app.cell(hide_code=True)
def _(all_convos, mo, upload_confirmation):
    upload_confirmation

    duplicates = mo.sql(f"""
        SELECT *
        FROM all_convos
        WHERE "Voter File VANID" IN (
            SELECT "Voter File VANID"
            FROM all_convos
            GROUP BY "Voter File VANID"
            HAVING COUNT(*) > 1
        ) ORDER BY "Voter File VANID";
    """)

    dup_rows = mo.ui.table(duplicates, selection="multi")
    dup_rows
    return (dup_rows,)


@app.cell
def _(all_convos, duckdb, dup_rows, mo):
    ignore_rows = dup_rows.value

    convos = duckdb.sql(f"""
        SELECT * FROM all_convos
        EXCEPT SELECT * FROM ignore_rows
    """).pl()

    mo.md(f"""
    ## Selected rows to ignore for metric results:
    """)
    return convos, ignore_rows


@app.cell
def _(ignore_rows):
    ignore_rows
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    <div style="height: 24px;"></div>
    """)
    return


@app.cell
def _(convos, mo):
    columns = convos.columns

    col_defaults = {
        "van_id": "Voter File VANID",
        "canvaser": "CanvassedBy",
        "first_rating": "DC Iter: 1st Rating",
        "final_rating": "DC Iter: Final Rate",
        "emo_connect": "DC Iter: Emo Connect",
    }

    map_van_id = mo.ui.dropdown(
        columns,
        value=col_defaults["van_id"]
        if col_defaults["van_id"] in columns
        else None,
        label="",
    )
    map_canvasser = mo.ui.dropdown(
        columns,
        value=col_defaults["canvaser"]
        if col_defaults["canvaser"] in columns
        else None,
        label="",
    )
    map_first_rating = mo.ui.dropdown(
        columns,
        value=col_defaults["first_rating"]
        if col_defaults["first_rating"] in columns
        else None,
        label="",
    )
    map_final_rating = mo.ui.dropdown(
        columns,
        value=col_defaults["final_rating"]
        if col_defaults["final_rating"] in columns
        else None,
        label="",
    )
    map_emo_connect = mo.ui.dropdown(
        columns,
        value=col_defaults["emo_connect"]
        if col_defaults["emo_connect"] in columns
        else None,
        label="",
    )

    get_results_button = mo.ui.run_button(label="generate results")

    map_columns = mo.md(f"""
        # Step 4: Map Columns (if not populated)

        ### Please map your dataset columns:

        - **Voter ID:** {map_van_id}
        - **Canvasser:** {map_canvasser}
        - **First Rating:** {map_first_rating}
        - **Final Rating:** {map_final_rating}
        - **Emotional Connection:** {map_emo_connect}

        <div style="height: 24px;"></div>
        <div style="height: 24px;"></div>
        <div style="height: 24px;"></div>


        # Step 5: Get Results!
        {get_results_button}

        <div style="height: 24px;"></div>


    """)

    map_columns
    return (
        get_results_button,
        map_canvasser,
        map_emo_connect,
        map_final_rating,
        map_first_rating,
        map_van_id,
    )


@app.cell
def _(
    convos,
    get_results_button,
    map_canvasser,
    map_emo_connect,
    map_final_rating,
    map_first_rating,
    map_van_id,
    mo,
    num_knocks,
    pl,
):
    mo.stop(
        not get_results_button.value,  # mo.md("**Submit the form to continue.**")
    )

    van_id = map_van_id.value if map_van_id.value else None
    canvasser = map_canvasser.value if map_canvasser.value else None
    first_rating = map_first_rating.value if map_first_rating.value else None
    final_rating = map_final_rating.value if map_final_rating.value else None
    emo_connect = map_emo_connect.value if map_emo_connect.value else None

    # Then you can do
    num_canvassers = convos[canvasser].n_unique()
    doors_knocked = num_knocks
    partial_conversations = None
    completed_conversations = None
    total_conversations = convos[van_id].n_unique()
    end_against = None
    end_undecided = None
    end_supportive = None
    moved_up_at_all = None
    moved_into_higher_bucket = None
    moved_low_to_high = None
    moved_med_to_high = None
    moved_low_to_high = None
    movement_rate = None
    emotional_connections = convos.filter(pl.col(emo_connect) == "Yes").height
    return doors_knocked, num_canvassers


@app.cell
def _(doors_knocked, mo, num_canvassers):
    results = mo.md(f"""
        # RESULTS 🎉🎉🎉

        ##Canvassers: {num_canvassers}\n
        ##Doors knocked: {doors_knocked.value}\n

        <div style="height: 24px;"></div>
        <div style="height: 24px;"></div>
        <div style="height: 24px;"></div>

    """)
    results
    return (results,)


@app.cell(hide_code=True)
def _(mo, results):
    results

    mo.md(r"""
    # All Conversations:
    """)
    return


@app.cell(hide_code=True)
def _(convos, mo, results):
    results

    _df = mo.sql(
        f"""
        SELECT * FROM convos;
        """
    )
    return


if __name__ == "__main__":
    app.run()
