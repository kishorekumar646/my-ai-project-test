#!/usr/bin/env python3
"""
Manisha — Personal AI Assistant
Entry point. Run with: python main.py [--text] [--no-voice]
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.text import Text

PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))

from manisha.config import load_config
from manisha.core.brain import Brain
from manisha.core.context import build_morning_brief
from manisha.core.memory import Memory
from manisha.skills.calendar import CalendarManager
from manisha.skills.tasks import TaskManager
from manisha.skills.teams_calendar import TeamsCalendarManager
from manisha.voice.listener import Listener
from manisha.voice.speaker import Speaker

console = Console()


def print_banner() -> None:
    banner = Text()
    banner.append("  Manisha  ", style="bold magenta")
    banner.append("| Personal AI Assistant", style="dim")
    console.print(Panel(banner, border_style="magenta", padding=(0, 2)))


def print_listening() -> None:
    console.print("[bold cyan]Listening...[/bold cyan]", end="\r")


def print_thinking() -> None:
    console.print("[bold yellow]Thinking...  [/bold yellow]", end="\r")


def print_speaking(text: str, name: str) -> None:
    console.print(f"\n[bold magenta]{name}:[/bold magenta] {text}\n")


def print_user(text: str, name: str) -> None:
    console.print(f"[bold blue]{name}:[/bold blue] {text}")


async def run(text_mode: bool = False, no_voice: bool = False) -> None:
    print_banner()

    console.print("[dim]Loading config...[/dim]")
    config = load_config()

    # Initialize components
    memory = Memory(
        max_turns=config.ai.max_history_turns,
        persist_path=PROJECT_ROOT / ".manisha",
    )
    tasks = TaskManager(config.resolve(config.tasks_file))

    # Use Teams calendar if credentials are configured, otherwise local JSON
    if config.teams_enabled:
        console.print("[dim]Connecting to Microsoft Teams calendar...[/dim]")
        teams_cal = TeamsCalendarManager(
            client_id=config.teams_client_id,
            tenant_id=config.teams_tenant_id,
        )
        if not teams_cal.is_authenticated():
            teams_cal.authenticate()
        calendar = teams_cal
        console.print("[green]Teams calendar connected.[/green]")
    else:
        calendar = CalendarManager(config.resolve(config.calendar_file))

    voice_cfg = config.voice.active
    speaker = Speaker(voice=voice_cfg.voice, rate=voice_cfg.rate, pitch=voice_cfg.pitch)
    listener = Listener(
        model_size=config.stt.model,
        device=config.stt.device,
        language=config.stt.language,
        silence_threshold=config.stt.silence_threshold,
        silence_duration=config.stt.silence_duration,
        max_record_seconds=config.stt.max_record_seconds,
    )

    try:
        brain = Brain(config=config, memory=memory, tasks=tasks, calendar=calendar)
    except ValueError as e:
        console.print(f"[bold red]Error:[/bold red] {e}")
        sys.exit(1)

    # Morning brief
    brief = build_morning_brief(config.user.name, tasks, calendar)
    print_speaking(brief, config.manisha.name)
    if not no_voice:
        await speaker.speak_async(brief)

    if text_mode:
        console.print(f"[dim]Text mode active. Type your message and press Enter.[/dim]")
        console.print(f"[dim]Commands: 'quit' to exit, 'clear' to reset memory.[/dim]\n")
        await _text_loop(brain, speaker, config, no_voice)
    else:
        console.print(f"[dim]Voice mode active. Say '[bold]{' / '.join(config.manisha.wake_words[:2])}[/bold]' to activate.[/dim]")
        console.print(f"[dim]Press Ctrl+C to exit.\n[/dim]")
        await _voice_loop(brain, speaker, listener, config, no_voice)


async def _text_loop(brain: Brain, speaker: Speaker, config, no_voice: bool) -> None:
    while True:
        try:
            user_input = input(f"{config.user.name}: ").strip()
        except (EOFError, KeyboardInterrupt):
            console.print("\n[dim]Goodbye.[/dim]")
            break

        if not user_input:
            continue
        if user_input.lower() in ("quit", "exit", "bye"):
            farewell = f"Goodbye, {config.user.name}. Have a great day!"
            print_speaking(farewell, config.manisha.name)
            if not no_voice:
                await speaker.speak_async(farewell)
            break
        if user_input.lower() == "clear":
            brain.memory.clear()
            console.print("[dim]Memory cleared.[/dim]")
            continue

        print_user(user_input, config.user.name)
        print_thinking()

        response = brain.think(user_input)
        print_speaking(response, config.manisha.name)
        if not no_voice:
            await speaker.speak_async(response)


async def _voice_loop(
    brain: Brain,
    speaker: Speaker,
    listener: Listener,
    config,
    no_voice: bool,
) -> None:
    wake_words = config.manisha.wake_words

    while True:
        try:
            # Wait for wake word
            console.print("[dim]Waiting for wake word...[/dim]", end="\r")
            detected = listener.listen_for_wake_word(wake_words, chunk_seconds=2.0)

            if not detected:
                continue

            console.print("[bold cyan]Wake word detected![/bold cyan]")

            # Acknowledge
            ack = "Yes?"
            print_speaking(ack, config.manisha.name)
            if not no_voice:
                await speaker.speak_async(ack)

            # Listen for command
            print_listening()
            user_text = listener.listen_once(max_seconds=config.stt.max_record_seconds)

            if not user_text:
                console.print("[dim]Didn't catch that.[/dim]")
                continue

            print_user(user_text, config.user.name)
            print_thinking()

            response = brain.think(user_text)
            print_speaking(response, config.manisha.name)
            if not no_voice:
                await speaker.speak_async(response)

        except KeyboardInterrupt:
            console.print("\n[dim]Goodbye.[/dim]")
            break
        except Exception as e:
            console.print(f"[bold red]Error:[/bold red] {e}")
            continue


def auth_teams() -> None:
    """One-time Microsoft Teams authentication flow."""
    print_banner()
    config = load_config()
    if not config.teams_client_id:
        console.print("[bold red]Error:[/bold red] TEAMS_CLIENT_ID not set in .env file.")
        console.print("Follow the Azure setup guide in README.md first.")
        sys.exit(1)

    teams_cal = TeamsCalendarManager(
        client_id=config.teams_client_id,
        tenant_id=config.teams_tenant_id,
    )
    success = teams_cal.authenticate()
    if success:
        console.print("\n[bold green]Teams calendar is now set up![/bold green]")
        console.print("Run [bold]python main.py --text[/bold] to start Manisha.")
    else:
        console.print("\n[bold red]Authentication failed.[/bold red] Check your Client ID and try again.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Manisha — Personal AI Assistant")
    parser.add_argument("--text", action="store_true", help="Text-only mode (no microphone)")
    parser.add_argument("--no-voice", action="store_true", help="Disable TTS output")
    parser.add_argument("--auth-teams", action="store_true", help="Authenticate with Microsoft Teams (run once)")
    args = parser.parse_args()

    if args.auth_teams:
        auth_teams()
        return

    asyncio.run(run(text_mode=args.text, no_voice=args.no_voice))


if __name__ == "__main__":
    main()
