# scheduler.py - Create/delete scheduled tasks
# Implements using PowerShell's Register-ScheduledTask to create highest privilege daily tasks
import subprocess
import json

def create_daily_task(task_name: str, exe_path: str, args: str, hour: int = 3, minute: int = 0):
    """Create a daily scheduled task with highest privilege"""
    ps = fr'''
$action = New-ScheduledTaskAction -Execute "{exe_path}" -Argument '{args}'
$trigger = New-ScheduledTaskTrigger -Daily -At {hour:D2}:{minute:D2}
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERNAME" -LogonType S4U -RunLevel Highest
if (Get-ScheduledTask -TaskName "{task_name}" -ErrorAction SilentlyContinue) {{
  Unregister-ScheduledTask -TaskName "{task_name}" -Confirm:$false
}}
Register-ScheduledTask -TaskName "{task_name}" -Action $action -Trigger $trigger -Principal $principal -Description "Safe daily cleanup" -Force
'''
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps], check=True)

def remove_task_if_exists(task_name: str):
    """Remove scheduled task if it exists"""
    ps = fr'''
if (Get-ScheduledTask -TaskName "{task_name}" -ErrorAction SilentlyContinue) {{
  Unregister-ScheduledTask -TaskName "{task_name}" -Confirm:$false
  Write-Output "Task removed"
}} else {{
  Write-Output "Task not found"
}}
'''
    result = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
        check=False, capture_output=True, text=True
    )
    return result.stdout.strip()

def query_task_status(task_name: str) -> dict:
    """Query scheduled task status"""
    ps = fr'''
$task = Get-ScheduledTask -TaskName "{task_name}" -ErrorAction SilentlyContinue
if ($task) {{
  $info = Get-ScheduledTaskInfo -TaskName "{task_name}" -ErrorAction SilentlyComplete
  @{{
    Name = $task.TaskName
    State = $task.State.ToString()
    LastRunTime = if ($info.LastRunTime) {{ $info.LastRunTime.ToString("yyyy-MM-dd HH:mm:ss") }} else {{ "Never" }}
    NextRunTime = if ($info.NextRunTime) {{ $info.NextRunTime.ToString("yyyy-MM-dd HH:mm:ss") }} else {{ "N/A" }}
    LastTaskResult = if ($info.LastTaskResult) {{ $info.LastTaskResult }} else {{ 0 }}
  }} | ConvertTo-Json -Compress
}} else {{
  "null"
}}
'''
    result = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
        check=False, capture_output=True, text=True
    )
    
    output = result.stdout.strip()
    if output and output != "null":
        try:
            return json.loads(output)
        except:
            return {"Name": task_name, "State": "Unknown"}
    return None
