import marimo

__generated_with = "0.20.2"
app = marimo.App(width="full", sql_output="polars")


@app.cell
def _():
    import marimo as mo
    import duckdb
    import polars as pl
    from io import BytesIO

    # Allow multiple files
    f = mo.ui.file(
        kind="area",
        filetypes=[".csv"],
        multiple=True,
        label="## Drag and drop files here, or click to open file browser",
    )
    num_knocks = mo.ui.number(start=None, label="### Doors knocked:")

    step_1_and_2 = mo.md(f"""
    # Step1 (optional): Enter Number of Doors Knocked
    ### *find this number in the mini-van report*
    {num_knocks}

    <div style="height: 24px;"></div>
    <div style="height: 24px;"></div>
    <div style="height: 24px;"></div>


    # Step 2: Upload File
    {f}

    """)
    step_1_and_2
    return BytesIO, f, mo, num_knocks, pl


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
            + "__"
            + pl.col("SurveyQuestionId").cast(pl.Utf8)
        ).alias("question_col")
    )

    # Pivot
    convos = df_w_cols.pivot(
        index=index_cols,
        on="question_col",
        values="SurveyResponseName",
        aggregate_function="first",
        sort_columns=True,  # ensures predictable order
    )

    # 🔹 Flag duplicate conversations per VANID
    convos = convos.with_columns(
        (pl.len().over("Voter File VANID") > 1).alias("is_duplicate")
    )
    return (convos,)


@app.cell(hide_code=True)
def _(convos, df, mo, num_knocks):
    num_survey_rows = df.height
    num_convo_rows = convos.height

    knocks_validation = (
        "❌ No knocks entered above\n"
        if num_knocks.value == 0 or num_knocks.value is None
        else f"✅ **{num_knocks.value} knocks recorded**\n"
    )
    convos_validation = f"✅ **{num_survey_rows} survey answers processed into {num_convo_rows} conversation records.**"

    upload_confirmation = mo.md(f"""
    ### {knocks_validation}
    ### {convos_validation}

    <div style="height: 24px;"></div>
    <div style="height: 24px;"></div>
    <div style="height: 24px;"></div>

    """)

    upload_confirmation
    return


@app.cell
def _(convos, mo):
    # if not proceed_to_map_button.value:
    #     mo.stop()

    columns = convos.columns

    map_van_id = mo.ui.dropdown(columns, label="")
    map_canvasser = mo.ui.dropdown(columns, label="")
    map_first_rating = mo.ui.dropdown(columns, label="")
    map_final_rating = mo.ui.dropdown(columns, label="")
    map_emo_connect = mo.ui.dropdown(columns, label="")

    get_results_button = mo.ui.run_button(label="generate results")


    map_columns = mo.md(f"""
        # Step 3: Map Columns

        ### Please map your dataset columns:

        - **Voter ID:** {map_van_id}
        - **Canvasser:** {map_canvasser}
        - **First Rating:** {map_first_rating}
        - **Final Rating:** {map_final_rating}
        - **Emotional Connection:** {map_emo_connect}

        <div style="height: 24px;"></div>
        <div style="height: 24px;"></div>
        <div style="height: 24px;"></div>


        # Step 4: Get Results!
        {get_results_button}

        <div style="height: 24px;"></div>
        <div style="height: 24px;"></div>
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
        not get_results_button.value, # mo.md("**Submit the form to continue.**")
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

        Canvassers: {num_canvassers}\n
        Doors knocked: {doors_knocked.value}\n

    """)
    results
    return (results,)


@app.cell(hide_code=True)
def _(mo, results):
    results

    mo.md(r"""
    ## Duplicate convo entries:
    """)
    return


@app.cell(hide_code=True)
def _(convos, mo, results):
    results

    _df = mo.sql(
        f"""
        SELECT * FROM convos WHERE is_duplicate = 1;
        """
    )
    return


@app.cell(hide_code=True)
def _(mo, results):
    results

    mo.md(r"""
    ## All Conversations:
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
