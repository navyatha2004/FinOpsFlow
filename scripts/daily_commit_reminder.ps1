Add-Type -AssemblyName System.Windows.Forms
[System.Windows.Forms.MessageBox]::Show(
    "Review today's FinOpsFlow changes and commit meaningful work before 5:00 p.m. No empty or artificial commits.",
    "FinOpsFlow daily commit reminder",
    [System.Windows.Forms.MessageBoxButtons]::OK,
    [System.Windows.Forms.MessageBoxIcon]::Information
) | Out-Null
