"""
Claude Computer Use Demo
Shows how to use Claude's computer use capability with practical examples.
Note: Uses claude-sonnet-5-5 with the GA computer toolset (computer_toolset_20260801,
no beta header). Claude calls member tools (screenshot, left_click, type, ...) as
separate tool_use blocks; every tool_result must echo toolset_name="computer".
Only screenshots are real here; all other computer actions are simulated.
"""
import anthropic
import base64
import subprocess
import json
import os
from pathlib import Path

import sys

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
if not ANTHROPIC_API_KEY:
    print("❌ Error: ANTHROPIC_API_KEY environment variable not set")
    print("   Fix: export ANTHROPIC_API_KEY='sk-ant-...'")
    print("   Get a key: https://console.anthropic.com")
    sys.exit(1)
client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

def take_screenshot() -> str:
    """Take screenshot and return as base64"""
    try:
        # Linux/Mac
        subprocess.run(["scrot", "/tmp/screenshot.png"], check=True, capture_output=True)
    except FileNotFoundError:
        try:
            subprocess.run(["import", "-window", "root", "/tmp/screenshot.png"], check=True, capture_output=True)
        except Exception:
            # Create a test image if no screenshot tool available
            from PIL import Image, ImageDraw
            img = Image.new('RGB', (1280, 720), color='white')
            draw = ImageDraw.Draw(img)
            draw.text((400, 300), "Computer Use Demo Screen", fill='black')
            img.save("/tmp/screenshot.png")
    
    with open("/tmp/screenshot.png", "rb") as f:
        return base64.standard_b64encode(f.read()).decode()

def run_bash(command: str) -> str:
    """Execute a bash command safely"""
    safe_commands = ["ls", "cat", "echo", "pwd", "date", "python3", "pip"]
    cmd_name = command.strip().split()[0]
    if cmd_name not in safe_commands:
        return f"Command '{cmd_name}' not in allowlist for safety"
    result = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=10)
    return result.stdout + result.stderr

def handle_tool_call(tc) -> dict:
    """Build the tool_result for one tool_use block."""
    result = {"type": "tool_result", "tool_use_id": tc.id}

    if tc.name not in ("bash", "str_replace_based_edit_tool"):
        # Computer toolset member. The action is the block's name (screenshot, left_click, ...), not input["action"].
        result["toolset_name"] = "computer"
        if tc.name in ("screenshot", "zoom"):
            result["content"] = [{
                "type": "image",
                "source": {"type": "base64", "media_type": "image/png", "data": take_screenshot()},
            }]
        else:
            result["content"] = f"OK (action {tc.name} simulated)"
    elif tc.name == "bash":
        result["content"] = run_bash(tc.input.get("command", ""))
    else:
        result["content"] = f"Editor action {tc.input.get('command', '')} on {tc.input.get('path', '')} simulated"
    return result


def computer_use_task(task: str, max_iterations: int = 10) -> str:
    """Run a computer use task with tool loop"""
    print(f"\n🖥️  Computer Use Task: {task}")
    
    tools = [
        # Computer toolset: no name, no display size, no beta header.
        {"type": "computer_toolset_20260801"},
        {"type": "bash_20250124", "name": "bash"},
        {"type": "text_editor_20250728", "name": "str_replace_based_edit_tool"},
    ]

    messages = [{"role": "user", "content": task}]
    
    for i in range(max_iterations):
        response = client.messages.create(
            model="claude-sonnet-5-5",
            max_tokens=16000,
            tools=tools,
            messages=messages,
        )
        
        print(f"  Iteration {i+1}: stop_reason={response.stop_reason}")
        
        if response.stop_reason == "end_turn":
            for block in response.content:
                if block.type == "text":
                    return block.text
            return "Task completed"
        
        tool_calls = [b for b in response.content if b.type == "tool_use"]
        if not tool_calls:
            break
        
        messages.append({"role": "assistant", "content": response.content})
        
        tool_results = []
        for tc in tool_calls:
            print(f"    Tool: {tc.name}({list(tc.input.keys())})")
            
            tool_results.append(handle_tool_call(tc))

        messages.append({"role": "user", "content": tool_results})
    
    return "Max iterations reached"

def demo_examples():
    """Run several example tasks"""
    examples = [
        "List all Python files in the current directory and tell me what each one does based on its name",
        "Show me the current date and time, then calculate how many days until December 31st",
        "Create a simple Python script that prints 'Hello from Claude Computer Use!' and explain what it does",
    ]
    
    print("=" * 60)
    print("🖥️  Claude Computer Use Demo")
    print("=" * 60)
    
    for i, task in enumerate(examples, 1):
        print(f"\n📋 Example {i}: {task}")
        result = computer_use_task(task, max_iterations=5)
        print(f"\n✅ Result:\n{result}")
        print("-" * 40)

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        task = " ".join(sys.argv[1:])
        result = computer_use_task(task)
        print(f"\nResult: {result}")
    else:
        demo_examples()
