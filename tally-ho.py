import marimo

__generated_with = "0.20.4"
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
def _(BytesIO, duckdb, f):
    # df = pl.read_csv(BytesIO(f.contents()))
    df = duckdb.read_csv(BytesIO(f.contents()))
    # df = duckdb.sql(f"""SELECT * FROM read_csv_auto(?)""", [f.contents()]).pl
    df
    return (df,)


@app.cell
def _(df, duckdb):
    # stacked columns
    stacked_cols = {
        "SurveyQuestionId",
        "SurveyResponseId",
        "Cycle",
        "SurveyQuestionType",
        "SurveyQuestionLongName",
        "SurveyResponseName",
    }


    # grouping columns
    group_cols = ", ".join([f'"{col}"' for col in [
            "Voter File VANID",
            "FirstName",
            "LastName",
            "DateCreated",
            "DateCanvassed",
            "CanvassedBy",
    ]])

    # question column
    question_col = "SurveyQuestionLongName"
    answer_col = "SurveyResponseName"

    # 1️⃣ get distinct questions dynamically
    questions = [ 
        row[0] for row in duckdb.sql(f"""
            SELECT DISTINCT "{question_col}"
            FROM df
            ORDER BY 1
        """).fetchall()
    ]

    # 2️⃣ build conditional pivot columns
    pivot_cols = ", ".join(
        f'first("{answer_col}") FILTER (WHERE "{question_col}" = \'{q}\') AS "{q}"'
        for q in questions
    )

    # 3️⃣ execute query and get Polars dataframe
    pivoted = duckdb.sql(f"""
        SELECT {group_cols}, {pivot_cols}
        FROM df
        GROUP BY {group_cols}
    """).pl()

    pivoted

    # test_questions = duckdb.sql(f"""
    #     SELECT DISTINCT "{question_col}"
    #     FROM df
    #     ORDER BY 1
    # """)
        # .pl()["SurveyQuestionLongName"].to_list()
    # print(test_questions.fetchall())
    # print([q[0] for q in test_questions.fetchall()])

    # # Derive index columns dynamically
    # index_cols = [c for c in df.columns if c not in stacked_cols]

    # # Create stable pivot column: ID + Name
    # # df_w_cols = df.with_columns(
    # #     (
    # #         pl.col("SurveyQuestionLongName")
    # #         # + "__"
    # #         # + pl.col("SurveyQuestionId").cast(pl.Utf8)
    # #     ).alias("question_col")
    # # )
    # df_w_cols = duckdb.sql(f"""SELECT *,"SurveyQuestionLongName" AS question_col FROM df""").pl()

    # # Pivot
    # pivoted = df_w_cols.pivot(
    #     index=index_cols,
    #     on="question_col",
    #     values="SurveyResponseName",
    #     aggregate_function="first",
    #     sort_columns=True,  # ensures predictable order
    # )
    return (pivoted,)


@app.cell
def _(df, mo, pivoted):
    df

    # Get available columns from your dataframe
    columns = pivoted.columns

    # Define logical names and default column mappings
    col_defaults = {
        "van_id": "Voter File VANID",
        "person_name": "FirstName",
        "date": "DateCreated",
        "canvaser": "CanvassedBy",
        "first_rating": "DC Iter: 1st Rating",
        "final_rating": "DC Iter: Final Rate",
        "emo_connect": "DC Iter: Emo Connect",
        "duration": "DC Iter: Duration",
    }

    # Create a dictionary to hold dropdown widgets dynamically
    dropdowns = {}

    for logical_name, default_name in col_defaults.items():
        dropdowns[logical_name] = mo.ui.dropdown(
            columns,
            value=default_name if default_name in columns else None,
            label="",
        )

    # Generate the Markdown display dynamically
    map_columns_md = mo.md(f"""
    # Step 3: Map Columns (if not populated)

    ### Please map your dataset columns:

    - **Voter ID:** {dropdowns["van_id"]}
    - **First Name:** {dropdowns["person_name"]}
    - **Date Created:** {dropdowns["date"]}
    - **Canvasser:** {dropdowns["canvaser"]}
    - **First Rating:** {dropdowns["first_rating"]}
    - **Final Rating:** {dropdowns["final_rating"]}
    - **Emotional Connection:** {dropdowns["emo_connect"]}
    - **Duration:** {dropdowns["duration"]}

    <div style="height: 24px;"></div>

    """)

    map_columns_md
    return dropdowns, map_columns_md


@app.cell
def _(dropdowns, map_columns_md, mo):
    map_columns_md

    # column titles (strings)
    van_id = dropdowns["van_id"].value
    canvasser = dropdowns["canvaser"].value
    first_rating = dropdowns["first_rating"].value
    final_rating = dropdowns["final_rating"].value
    emo_connect = dropdowns["emo_connect"].value

    process_file_button = mo.ui.run_button(label="process file")

    process_file = mo.md(f"""
        {process_file_button}

        <div style="height: 24px;"></div>


    """)

    process_file
    return (
        canvasser,
        emo_connect,
        final_rating,
        first_rating,
        process_file_button,
        van_id,
    )


@app.cell(hide_code=True)
def _(df, dropdowns, duckdb, mo, num_knocks, pivoted, process_file_button):
    mo.stop(
        not process_file_button.value,  # mo.md("**Submit the form to continue.**")
    )

    readable_cols = [selection.value for selection in dropdowns.values()]
    # readable_cols = ", ".join(f'"{c}"' for c in readable_cols)

    all_convos = pivoted.select(readable_cols)

    num_survey_rows = duckdb.sql("select count(*) from df").fetchone()[0]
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
    return all_convos, upload_confirmation


@app.cell(hide_code=True)
def _(mo, upload_confirmation):
    upload_confirmation

    mo.md(r"""
    # Step 4 (optional): Select Duplicate Entries to Ignore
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
def _(all_convos, duckdb, dup_rows, final_rating, first_rating, mo):
    ignore_rows = dup_rows.value

    # remove where/and lines in convos query later when final_rating col is just numbers
    convos = duckdb.sql(f"""
        SELECT * FROM all_convos
        EXCEPT SELECT * FROM ignore_rows
    """).pl()

    scale_ratings = duckdb.sql(f"""
        SELECT
            TRY_CAST("{first_rating}" AS INTEGER) AS first_rating,
            TRY_CAST("{final_rating}" AS INTEGER) AS final_rating
        FROM convos
        WHERE TRY_CAST("{final_rating}" AS INTEGER) IS NOT NULL
    """).pl()

    mo.md(f"""
    ## Selected rows to ignore for metric results:
    """)
    return convos, ignore_rows, scale_ratings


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
def _():
    # add data editor for edge cases
    return


@app.cell
def _(ignore_rows, mo):
    ignore_rows

    get_results_button = mo.ui.run_button(label="generate results")

    get_results = mo.md(f"""
        # Step 5: Get Results!
        {get_results_button}

        <div style="height: 24px;"></div>


    """)

    get_results
    return (get_results_button,)


@app.cell
def _(
    canvasser,
    convos,
    emo_connect,
    get_results_button,
    mo,
    num_knocks,
    pl,
    scale_ratings,
    van_id,
):
    mo.stop(
        not get_results_button.value,  # mo.md("**Submit the form to continue.**")
    )

    # Then you can do
    num_canvassers = convos[canvasser].n_unique()
    doors_knocked = num_knocks
    total_conversations = convos[van_id].n_unique()
    completed_conversations = scale_ratings["final_rating"].count()
    partial_conversations = total_conversations - completed_conversations

    end_against = scale_ratings.filter(pl.col("final_rating") <= 3).height
    end_undecided = scale_ratings.filter(
        (pl.col("final_rating") >= 4) & (pl.col("final_rating") <= 6)
    ).height
    end_supportive = scale_ratings.filter(pl.col("final_rating") >= 7).height

    moved_up_at_all = scale_ratings.select(
        (
            pl.col("final_rating").cast(pl.Int64)
            > pl.col("first_rating").cast(pl.Int64)
        )
        .fill_null(False)
        .sum()
    ).item()

    moved_low_to_high = scale_ratings.select(
        (
            pl.col("first_rating").cast(pl.Int64).is_between(0, 3)
            & pl.col("final_rating").cast(pl.Int64).is_between(7, 10)
        )
        .fill_null(False)
        .sum()
    ).item()
    moved_mid_to_high = scale_ratings.select(
        (
            pl.col("first_rating").cast(pl.Int64).is_between(4, 6)
            & pl.col("final_rating").cast(pl.Int64).is_between(7, 10)
        )
        .fill_null(False)
        .sum()
    ).item()
    moved_low_to_mid = scale_ratings.select(
        (
            pl.col("first_rating").cast(pl.Int64).is_between(0, 3)
            & pl.col("final_rating").cast(pl.Int64).is_between(4, 6)
        )
        .fill_null(False)
        .sum()
    ).item()

    moved_into_higher_bucket = sum(
        [moved_low_to_high, moved_mid_to_high, moved_low_to_mid]
    )
    starting_tens = scale_ratings.filter(pl.col("first_rating") == 10).height
    movement_rate = round(
        (moved_into_higher_bucket / (completed_conversations - starting_tens))
        * 100,
        1,
    )
    emotional_connections = convos.filter(pl.col(emo_connect) == "Yes").height
    return (
        completed_conversations,
        doors_knocked,
        emotional_connections,
        end_against,
        end_supportive,
        end_undecided,
        moved_into_higher_bucket,
        moved_up_at_all,
        movement_rate,
        num_canvassers,
    )


@app.cell
def _(
    completed_conversations,
    doors_knocked,
    emotional_connections,
    end_against,
    end_supportive,
    end_undecided,
    mo,
    moved_into_higher_bucket,
    moved_up_at_all,
    movement_rate,
    num_canvassers,
):
    results = mo.md(f"""
        # RESULTS 🎉🎉🎉

        - ##💃🏽 Canvassers: {num_canvassers}\n
        - ##🚪 Doors knocked: {doors_knocked.value}\n
        - ##✅ Completed conversations: {completed_conversations}\n
            - ##👎 Ended against (0-3): {end_against}\n
            - ##🤔 Ended undecided (4-6): {end_undecided}\n
            - ##👍 Ended supportive (7-10): {end_supportive}\n
            - ##⬆️ Moved up any amount: {moved_up_at_all}\n
            - ##🪣 Moved into higher bucket: {moved_into_higher_bucket}\n
            - ##📈 Bucket move rate: {movement_rate}%\n
        - ##🌈💙 Emotional connections: {emotional_connections}\n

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

    editor = mo.ui.data_editor(convos).form(bordered=False)
    convos
    return


if __name__ == "__main__":
    app.run()
