import marimo

__generated_with = "0.20.4"
app = marimo.App(width="full", sql_output="polars")


@app.cell
def _():
    import marimo as mo
    import duckdb
    import polars as pl
    from io import BytesIO
    import numpy

    block_output = None

    # Allow multiple files
    f = mo.ui.file(
        kind="area",
        filetypes=[".csv"],
        multiple=False,
        label="## Drag and drop file here, or click to open file browser",
    )

    num_knocks = mo.ui.number(start=None, label="### Doors knocked:")
    knock_entry = mo.md(f"""
    # Step 1 (optional): Enter Number of Doors Knocked
    ### *find this number in the mini-van report*
    {num_knocks}

    <div style="height: 24px;"></div>
    <div style="height: 24px;"></div>


    # Step 2: Upload File
    {f}

    """)
    knock_entry
    return BytesIO, duckdb, f, mo, num_knocks


@app.cell
def _(BytesIO, duckdb, f, mo):
    mo.stop(not f.value)
    df = duckdb.read_csv(BytesIO(f.contents()))
    return (df,)


@app.cell
def _(df, duckdb):
    # Pivotting

    # grouping columns
    group_cols = [
        "Voter File VANID",
        "FirstName",
        "LastName",
        "DateCreated",
        "DateCanvassed",
        "CanvassedBy",
    ]
    group_cols = ", ".join(f'"{col}"' for col in group_cols)

    # question column
    question_col = "SurveyQuestionLongName"
    answer_col = "SurveyResponseName"

    # 1️⃣ get distinct questions dynamically
    questions = [
        row[0]
        for row in duckdb.sql(f"""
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
    """).to_view("pivoted")
    return (pivoted,)


@app.cell
def _(df, mo, pivoted):
    # Map new columns from pivot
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
    # Button to process columns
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
    readable_cols = ", ".join(f'"{c}"' for c in readable_cols)

    all_convos = duckdb.sql(f"select {readable_cols} from pivoted")

    num_survey_rows = duckdb.sql("select count(*) from df").fetchone()[0]
    num_convo_rows = duckdb.sql("select count(*) from pivoted").fetchone()[0]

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
    # Step 4 (optional): Handle/Ignore Duplicate & NULL Entries
    """)
    return


@app.cell(hide_code=True)
def _(
    all_convos,
    duckdb,
    final_rating,
    first_rating,
    mo,
    upload_confirmation,
    van_id,
):
    # Duplicate entry check
    upload_confirmation

    duplicate_nulls = duckdb.sql(f"""
        SELECT 
               CASE
                   WHEN dup_van."{van_id}" IS NOT NULL 
                        AND (ac."{first_rating}" IS NULL OR ac."{final_rating}" IS NULL)
                        THEN 'duplicate & null scale'
                   WHEN dup_van."{van_id}" IS NOT NULL THEN 'duplicate'
                   WHEN ac."{first_rating}" IS NULL OR ac."{final_rating}" IS NULL THEN 'null scale'
               END AS error,
               ac.*
        FROM all_convos ac
        LEFT JOIN (
            SELECT "{van_id}"
            FROM all_convos
            GROUP BY "{van_id}"
            HAVING COUNT(*) > 1
        ) dup_van
        ON ac."{van_id}" = dup_van."{van_id}"
        WHERE dup_van."{van_id}" IS NOT NULL
           OR ac."{first_rating}" IS NULL
           OR ac."{final_rating}" IS NULL
        ORDER BY ac."{van_id}", error;
    """).pl()

    dup_null_rows = mo.ui.table(duplicate_nulls, selection="multi", page_size=100)
    dup_null_rows
    return (dup_null_rows,)


@app.cell
def _(all_convos, duckdb, dup_null_rows, final_rating, first_rating, mo):
    # Fill final tables for metric calculations
    ignore_rows = dup_null_rows.value

    # remove where/and lines in convos query later when final_rating col is just numbers
    convos = duckdb.sql(f"""
        SELECT * FROM all_convos
        EXCEPT SELECT * EXCLUDE("error") FROM ignore_rows
    """)

    scale_ratings = duckdb.sql(f"""
        SELECT
            TRY_CAST("{first_rating}" AS INTEGER) AS first_rating,
            TRY_CAST("{final_rating}" AS INTEGER) AS final_rating
        FROM convos
        WHERE
            TRY_CAST("{first_rating}" AS INTEGER) IS NOT NULL
            AND TRY_CAST("{final_rating}" AS INTEGER) IS NOT NULL
    """)

    mo.md(f"""
    ## Selected rows to ignore for metric results:
    """)
    return convos, ignore_rows


@app.cell
def _(ignore_rows):
    # Show selected rows to ignore key metrics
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
    # Button to generate results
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
    duckdb,
    emo_connect,
    get_results_button,
    mo,
    num_knocks,
    van_id,
):
    # Metrics calculations
    mo.stop(
        not get_results_button.value,  # mo.md("**Submit the form to continue.**")
    )


    def result(sql_string):
        return duckdb.sql(f"{sql_string}").fetchone()[0]


    num_canvassers = result(
        f"""select count(distinct "{canvasser}") from convos"""
    )
    doors_knocked = num_knocks.value
    total_conversations = result(
        f"""select count(distinct "{van_id}") from convos"""
    )

    completed_conversations = result(f"""
        select count(*) from scale_ratings
        where
            first_rating is not null
            and final_rating is not null
    """)
    partial_conversations = total_conversations - completed_conversations

    end_against = result(
        f"""select count(*) from scale_ratings where final_rating <= 3"""
    )
    end_undecided = result(f"""
        select count(*) from scale_ratings
        where final_rating >= 4 and final_rating <= 6
    """)
    end_supportive = result(
        f"""select count(*) from scale_ratings where final_rating >= 7"""
    )

    moved_up_at_all = result(f"""
        select count(*) from scale_ratings
        where final_rating > first_rating
    """)

    low_to_high = result(f"""
        select count(*) from scale_ratings
        where first_rating <= 3 and final_rating >= 7
    """)

    mid_to_high = result(f"""
        select count(*) from scale_ratings
        where (first_rating between 4 and 6) and final_rating >= 7
    """)

    low_to_mid = result(f"""
        select count(*) from scale_ratings
        where first_rating <= 3 and (final_rating between 4 and 6)
    """)

    bucket_moved = low_to_high + mid_to_high + low_to_mid

    starting_tens = result(
        f"""select count(*) from scale_ratings where first_rating = 10"""
    )
    denom = completed_conversations - starting_tens
    movement_rate = round((bucket_moved / denom) * 100, 1) if denom else 0

    emotional_connections = result(
        f"""select count(*) from convos where lower("{emo_connect}") = 'yes' """
    )
    return (
        bucket_moved,
        completed_conversations,
        doors_knocked,
        emotional_connections,
        end_against,
        end_supportive,
        end_undecided,
        moved_up_at_all,
        movement_rate,
        num_canvassers,
    )


@app.cell
def _(
    bucket_moved,
    completed_conversations,
    doors_knocked,
    emotional_connections,
    end_against,
    end_supportive,
    end_undecided,
    mo,
    moved_up_at_all,
    movement_rate,
    num_canvassers,
):
    # Results message
    results = mo.md(f"""
        # RESULTS 🎉🎉🎉

        - ##💃🏽 Canvassers: {num_canvassers}\n
        - ##🚪 Doors knocked: {doors_knocked}\n
        - ##✅ Completed conversations: {completed_conversations}\n
            - ##👎 Ended against (0-3): {end_against}\n
            - ##🤔 Ended undecided (4-6): {end_undecided}\n
            - ##👍 Ended supportive (7-10): {end_supportive}\n
            - ##⬆️ Moved up any amount: {moved_up_at_all}\n
            - ##🪣 Moved into higher bucket: {bucket_moved}\n
            - ##📈 Bucket move rate (of moveable): {movement_rate}%\n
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
    # Final output of all convo records
    results

    # editor = mo.ui.data_editor(convos).form(bordered=False)
    mo.ui.table(convos, page_size=25)
    return


if __name__ == "__main__":
    app.run()
