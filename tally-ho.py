import marimo

__generated_with = "0.20.4"
app = marimo.App(width="full")


@app.cell
def _():
    import marimo as mo
    import duckdb
    import polars as pl
    from io import BytesIO
    import numpy

    # set mode (export vs report)

    mode = mo.ui.tabs(
        {"export": mo.md("export mode"), "report": mo.md("report mode")}
    )

    # Single files
    f = mo.ui.file(
        kind="area",
        filetypes=[".csv"],
        multiple=False,
        label="## Drag and drop file here, or click to open file browser",
    )

    num_knocks = mo.ui.number(start=None, label="### Doors knocked:")
    knock_entry = mo.md(f"""
    # Step 0: Select Mode
    ### *based on whether your csv in an export or a report*
    {mode}

    <div style="height: 24px;"></div>
    <div style="height: 24px;"></div>

    # Step 1 (optional): Enter Number of Doors Knocked
    ### *find this number in the mini-van report*
    {num_knocks}

    <div style="height: 24px;"></div>
    <div style="height: 24px;"></div>


    # Step 2: Upload File
    {f}

    """)
    knock_entry
    return BytesIO, duckdb, f, mo, mode, num_knocks


@app.cell
def _(BytesIO, duckdb, f, mo):
    mo.stop(not f.value)

    try:
        df = duckdb.read_csv(BytesIO(f.contents()))
        output = mo.md(f"""## ✅ file read successfully""")
    except Exception as e:
        output = mo.md(f"""
    ## ❌ Could not read CSV file

    <details>
    <summary>Technical error</summary>

    <pre>{e}</pre>

    </details>
    """)

    output
    return (df,)


@app.cell
def _(df, mo, mode):
    # Initial Mapping & Pivotting

    if mode.value == "export":
        initial_cols = {
            "van_id": "Voter File VANID",
            "person_name": "FirstName",
            "date": "DateCreated",
            "canvasser": "CanvassedBy",
            "question": "SurveyQuestionLongName",
            "answer": "SurveyResponseName",
        }
    elif mode.value == "report":
        initial_cols = {
            "van_id": "VANID",
            "person_name": "Contact Name",
            "date": "Date Applied",
            "canvasser": "Canvassed By",
            "question": "Survey Question Name",
            "answer": "Survey Response",
        }

    file_columns = df.columns

    initial_dropdowns = {}

    for my_name, initial_name in initial_cols.items():
        initial_dropdowns[my_name] = mo.ui.dropdown(
            file_columns,
            value=initial_name if initial_name in file_columns else None,
            label="",
        )

    # Generate the Markdown display dynamically
    map_initial_cols_md = mo.md(f"""
    # Step 3: Map Initial Columns (if not populated)

    ### Please map the columns from your file:

    - **Voter ID:** {initial_dropdowns["van_id"]}
    - **Person's Name:** {initial_dropdowns["person_name"]}
    - **Date Applied/Created:** {initial_dropdowns["date"]}
    - **Canvasser:** {initial_dropdowns["canvasser"]}
    - **Question:** {initial_dropdowns["question"]}
    - **Answer:** {initial_dropdowns["answer"]}

    <div style="height: 24px;"></div>

    """)

    map_initial_cols_md
    return (initial_dropdowns,)


@app.cell
def _(df, duckdb, initial_dropdowns, mo):
    van_id = initial_dropdowns["van_id"].value
    name = initial_dropdowns["person_name"].value
    date = initial_dropdowns["date"].value
    canvasser = initial_dropdowns["canvasser"].value
    question = initial_dropdowns["question"].value
    answer = initial_dropdowns["answer"].value

    # grouping columns
    group_cols_list = [van_id, name, date, canvasser]
    group_cols_sql = ", ".join(f'"{col}"' for col in group_cols_list)

    # 1️⃣ get distinct questions dynamically
    questions = [
        row[0]
        for row in duckdb.sql(f"""
            SELECT DISTINCT "{question}"
            FROM df
            ORDER BY 1
        """).fetchall()
    ]

    # 2️⃣ build safe conditional pivot columns
    pivot_cols = ", ".join(
        f'''first("{answer}") FILTER (WHERE "{question}" = '{q.replace("'", "''")}') AS "{q.replace('"', '""')}"'''
        for q in questions
    )

    # 3️⃣ execute query and get Polars dataframe
    pivoted = duckdb.sql(f"""
        SELECT {group_cols_sql}, {pivot_cols}
        FROM df
        GROUP BY {group_cols_sql}
    """).pl()

    map_surveys_button = mo.ui.run_button(label="next")
    map_surveys_button
    return (
        canvasser,
        date,
        group_cols_list,
        map_surveys_button,
        name,
        pivoted,
        van_id,
    )


@app.cell
def _(df, group_cols_list, map_surveys_button, mo, pivoted):
    # Map new columns from pivot
    mo.stop(
        not map_surveys_button.value,  # mo.md("**Submit the form to continue.**")
    )

    df

    # Define logical names and default column mappings
    pivot_col_defaults = {
        "first_rating": "DC Iter: 1st Rating",
        "final_rating": "DC Iter: Final Rate",
        "emo_connect": "DC Iter: Emo Connect",
        "duration": "DC Iter: Duration",
    }

    # Get available columns from your dataframe
    pivot_columns = [v for v in pivoted.columns if v not in group_cols_list]

    # Create a dictionary to hold dropdown widgets dynamically
    pivot_dropdowns = {}

    for logical_name, default_name in pivot_col_defaults.items():
        pivot_dropdowns[logical_name] = mo.ui.dropdown(
            pivot_columns,
            value=default_name if default_name in pivot_columns else None,
            label="",
        )

    # Generate the Markdown display dynamically
    map_pivot_cols_md = mo.md(f"""
    <div style="height: 24px;"></div>
    <div style="height: 24px;"></div>

    # Step 4: Map Survey Columns (if not populated)
    ### Please map your survey question columns:

    - **First Rating:** {pivot_dropdowns["first_rating"]}
    - **Final Rating:** {pivot_dropdowns["final_rating"]}
    - **Emotional Connection:** {pivot_dropdowns["emo_connect"]}
    - **Duration:** {pivot_dropdowns["duration"]}

    <div style="height: 24px;"></div>

    """)

    map_pivot_cols_md
    return map_pivot_cols_md, pivot_dropdowns


@app.cell
def _(map_pivot_cols_md, mo, pivot_dropdowns):
    # Button to process columns
    map_pivot_cols_md

    # column titles (strings)
    first_rating = pivot_dropdowns["first_rating"].value
    final_rating = pivot_dropdowns["final_rating"].value
    emo_connect = pivot_dropdowns["emo_connect"].value
    duration = pivot_dropdowns["duration"].value

    process_file_button = mo.ui.run_button(label="process file")

    process_file = mo.md(f"""
        {process_file_button}

        <div style="height: 24px;"></div>


    """)

    process_file
    return (
        duration,
        emo_connect,
        final_rating,
        first_rating,
        process_file_button,
    )


@app.cell
def _(
    canvasser,
    date,
    df,
    duckdb,
    duration,
    emo_connect,
    final_rating,
    first_rating,
    mo,
    name,
    num_knocks,
    pivoted,
    process_file_button,
    van_id,
):
    mo.stop(
        not process_file_button.value,  # mo.md("**Submit the form to continue.**")
    )

    # readable_cols = [selection.value for selection in pivot_dropdowns.values()]
    readable_cols = [
        van_id,
        name,
        date,
        canvasser,
        first_rating,
        final_rating,
        emo_connect,
        duration,
    ]
    readable_cols = ", ".join(f'"{c}"' for c in readable_cols)

    all_convos = duckdb.sql(f"select {readable_cols} from pivoted")

    process_counts = duckdb.sql(f"""
        SELECT
            (SELECT COUNT(*) FROM df) AS df_count,
            (SELECT COUNT(*) FROM pivoted) AS pivoted_count
    """)
    process_metrics = dict(zip(process_counts.columns, process_counts.fetchone()))
    num_survey_rows = process_metrics["df_count"]
    num_convo_rows = process_metrics["pivoted_count"]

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


@app.cell
def _(mo, upload_confirmation):
    upload_confirmation

    mo.md(r"""
    # Step 4 (optional): Handle/Ignore Duplicate & NULL Entries
    """)
    return


@app.cell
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
    return convos, ignore_rows, scale_ratings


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
    convos,
    duckdb,
    emo_connect,
    get_results_button,
    mo,
    num_knocks,
    scale_ratings,
    van_id,
):
    # Metrics calculations
    mo.stop(not get_results_button.value)

    metrics_query = duckdb.sql(f"""
        WITH

        rating_buckets AS (
            SELECT
                first_rating,
                final_rating,
                CASE
                    WHEN first_rating <= 3 THEN 'low'
                    WHEN first_rating BETWEEN 4 AND 6 THEN 'mid'
                    WHEN first_rating >= 7 THEN 'high'
                END AS first_bucket,
                CASE
                    WHEN final_rating <= 3 THEN 'low'
                    WHEN final_rating BETWEEN 4 AND 6 THEN 'mid'
                    WHEN final_rating >= 7 THEN 'high'
                END AS final_bucket
            FROM scale_ratings
        ),

        scale_metrics AS (
            SELECT
                COUNT(*) FILTER (WHERE first_rating IS NOT NULL AND final_rating IS NOT NULL) AS completed_conversations,
                COUNT(*) FILTER (WHERE final_bucket = 'low') AS end_against,
                COUNT(*) FILTER (WHERE final_bucket = 'mid') AS end_undecided,
                COUNT(*) FILTER (WHERE final_bucket = 'high') AS end_supportive,
                COUNT(*) FILTER (WHERE final_rating > first_rating) AS moved_up_at_all,
                COUNT(*) FILTER (WHERE first_bucket = 'low' AND final_bucket = 'high') AS low_to_high,
                COUNT(*) FILTER (WHERE first_bucket = 'mid' AND final_bucket = 'high') AS mid_to_high,
                COUNT(*) FILTER (WHERE first_bucket = 'low' AND final_bucket = 'mid') AS low_to_mid,
                COUNT(*) FILTER (WHERE first_rating = 10) AS starting_tens
            FROM rating_buckets
        ),

        convos_metrics AS (
            SELECT
                COUNT(DISTINCT "{canvasser}") AS num_canvassers,
                COUNT(DISTINCT "{van_id}") AS total_conversations,
                COUNT(*) FILTER (WHERE lower("{emo_connect}") = 'yes') AS emotional_connections
            FROM convos
        ),

        base_metrics AS (
            SELECT
                cm.num_canvassers,
                {num_knocks.value} AS doors_knocked,
                cm.total_conversations,
                sm.completed_conversations,
                sm.end_against,
                sm.end_undecided,
                sm.end_supportive,
                sm.moved_up_at_all,
                sm.low_to_high,
                sm.mid_to_high,
                sm.low_to_mid,
                sm.starting_tens,
                cm.emotional_connections
            FROM convos_metrics cm
            CROSS JOIN scale_metrics sm
        )

        -- Compute derived metrics
        SELECT
            *,
            total_conversations - completed_conversations AS partial_conversations,
            low_to_high + mid_to_high + low_to_mid AS bucket_moved,
            CASE
                WHEN completed_conversations - starting_tens = 0 THEN 0
                ELSE ROUND(
                    (low_to_high + mid_to_high + low_to_mid) * 100.0
                    / (completed_conversations - starting_tens),
                    1
                )
            END AS movement_rate
        FROM base_metrics
    """)

    metrics = dict(zip(metrics_query.columns, metrics_query.fetchone()))
    return (metrics,)


@app.cell
def _(metrics, mo):
    # Results message
    results = mo.md(f"""
        # RESULTS 🎉🎉🎉

        - ##💃🏽 Canvassers: {metrics["num_canvassers"]}\n
        - ##🚪 Doors knocked: {metrics["doors_knocked"]}\n
        - ##✅ Completed conversations: {metrics["completed_conversations"]}\n
            - ##👎 Ended against (0-3): {metrics["end_against"]}\n
            - ##🤔 Ended undecided (4-6): {metrics["end_undecided"]}\n
            - ##👍 Ended supportive (7-10): {metrics["end_supportive"]}\n
            - ##⬆️ Moved up any amount: {metrics["moved_up_at_all"]}\n
            - ##🪣 Moved into higher bucket: {metrics["bucket_moved"]}\n
            - ##📈 Bucket move rate (of moveable): {metrics["movement_rate"]}%\n
        - ##🌈💙 Emotional connections: {metrics["emotional_connections"]}\n

        <div style="height: 24px;"></div>
        <div style="height: 24px;"></div>
        <div style="height: 24px;"></div>

    """)
    results
    return (results,)


@app.cell
def _(mo, results):
    results

    mo.md(r"""
    # All Conversations:
    """)
    return


@app.cell
def _(convos, mo, results):
    # Final output of all convo records
    results

    # editor = mo.ui.data_editor(convos).form(bordered=False)
    mo.ui.table(convos, page_size=25)
    return


if __name__ == "__main__":
    app.run()
