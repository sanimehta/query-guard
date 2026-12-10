# reproduce.ps1: rebuild the database and results after the Spider data and Ollama model are set up.
# Generation takes hours; to skip it, restore reports/sqlguard_dump.sql instead (see docs/schema.md).
function Step($cmd) {
    Write-Host '>>' $cmd
    Invoke-Expression $cmd
    if ($LASTEXITCODE -ne 0) { throw ('step failed: ' + $cmd) }
}

Step 'psql sqlguard -f sql/schema.sql'
Step 'python -m src.load_questions --split dev'
Step 'python -m src.run_gold'
Step 'psql sqlguard -c ''DELETE FROM questions WHERE gold_error IS NOT NULL;'''
Step 'python -m pytest -q'
# generation is slow: run it separately, or restore the dump
# python -m src.generate --variant v1_schema
# foreach ($i in 1..3) { python -m src.generate --variant v1_schema --sample_index $i --temperature 0.7 }
Step 'python -m src.run_exec'
Step 'python -m src.label'
Step 'psql sqlguard -f sql/views.sql'
Step 'python -m src.plots_eda'
Step 'python -m src.features'
Step 'python -m src.evaluate'
