"""
Content Host CLI - Main entry point for carousel generation.
"""

import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.syntax import Syntax

from .llm_provider import get_llm_provider
from .mcp_client import MCPClient, OfflineMCPClient
from .pipeline import CarouselPipeline
from .schemas import Brand, Goal
from .storage import SpecStorage

app = typer.Typer(
    name="content-host",
    help="Figma Carousel Engine - Generate viral Instagram carousels"
)
console = Console()


def get_storage() -> SpecStorage:
    """Get storage instance."""
    output_dir = os.getenv("OUTPUT_DIR", "outputs")
    return SpecStorage(
        db_path=f"{output_dir}/specs.db",
        output_dir=output_dir
    )


async def get_mcp_client(offline: bool = False) -> MCPClient:
    """Get MCP client (offline or connected)."""
    if offline:
        return OfflineMCPClient()

    return MCPClient(
        brand_server_url=os.getenv("BRAND_SERVER_URL", "http://127.0.0.1:7331"),
        compliance_server_url=os.getenv("COMPLIANCE_SERVER_URL", "http://127.0.0.1:7332"),
        performance_server_url=os.getenv("PERFORMANCE_SERVER_URL", "http://127.0.0.1:7333"),
        research_server_url=os.getenv("RESEARCH_SERVER_URL", "http://127.0.0.1:7334"),
        figma_bridge_url=os.getenv("FIGMA_BRIDGE_URL", "http://127.0.0.1:7337"),
    )


@app.command()
def generate(
    brand: str = typer.Option(..., "--brand", "-b", help="Brand: notorios or lejuste"),
    topic: str = typer.Option(..., "--topic", "-t", help="Content topic"),
    goal: str = typer.Option("viral", "--goal", "-g", help="Goal: viral, educational, controversial_verified, promotional, storytelling"),
    n: int = typer.Option(1, "--n", "-n", help="Number of variants to generate"),
    slides: int = typer.Option(7, "--slides", "-s", help="Number of slides per carousel"),
    offline: bool = typer.Option(False, "--offline", help="Run in offline mode (mock MCP)"),
    dummy_llm: bool = typer.Option(False, "--dummy-llm", help="Use dummy LLM for testing")
):
    """Generate carousel spec(s) for a topic."""

    # Validate brand
    try:
        brand_enum = Brand(brand.lower())
    except ValueError:
        console.print(f"[red]Invalid brand: {brand}. Use 'notorios' or 'lejuste'[/red]")
        raise typer.Exit(1)

    # Validate goal
    try:
        goal_enum = Goal(goal.lower())
    except ValueError:
        valid_goals = [g.value for g in Goal]
        console.print(f"[red]Invalid goal: {goal}. Use one of: {valid_goals}[/red]")
        raise typer.Exit(1)

    console.print(Panel(
        f"[bold]Generating {n} carousel(s)[/bold]\n"
        f"Brand: {brand_enum.value}\n"
        f"Topic: {topic}\n"
        f"Goal: {goal_enum.value}\n"
        f"Slides: {slides}",
        title="Carousel Generation"
    ))

    async def run():
        # Setup
        storage = get_storage()
        llm = get_llm_provider("dummy" if dummy_llm else None)
        mcp = await get_mcp_client(offline)

        async with mcp:
            pipeline = CarouselPipeline(
                llm=llm,
                mcp_client=mcp,
                storage=storage,
                prompts_dir=Path(__file__).parent / "prompts"
            )

            with console.status("[bold green]Generating carousels..."):
                specs = await pipeline.generate(
                    brand=brand_enum,
                    topic=topic,
                    goal=goal_enum,
                    num_slides=slides,
                    variants=n
                )

            # Display results
            for i, spec in enumerate(specs, 1):
                console.print(f"\n[bold green]Variant {i}[/bold green] - ID: {spec.id}")
                console.print(f"File: outputs/{spec.brand.value}_{spec.id}.json")

                # Show slides
                table = Table(title="Slides")
                table.add_column("#", style="dim")
                table.add_column("Headline", style="cyan")
                table.add_column("Body Preview", style="white")

                for slide in spec.slides:
                    table.add_row(
                        str(slide.index + 1),
                        slide.headline[:40] + "..." if len(slide.headline) > 40 else slide.headline,
                        slide.body[:50] + "..." if len(slide.body) > 50 else slide.body
                    )

                console.print(table)
                console.print(f"\n[dim]CTA:[/dim] {spec.cta}")
                console.print(f"[dim]Hashtags:[/dim] {' '.join(spec.hashtags[:5])}")

        # Cleanup
        if hasattr(llm, 'close'):
            await llm.close()

    asyncio.run(run())
    console.print("\n[bold green]Done![/bold green]")


@app.command()
def list_specs(
    brand: Optional[str] = typer.Option(None, "--brand", "-b", help="Filter by brand"),
    limit: int = typer.Option(20, "--limit", "-l", help="Max results")
):
    """List generated carousel specs."""
    storage = get_storage()
    specs = storage.list_specs(brand=brand, limit=limit)

    if not specs:
        console.print("[yellow]No specs found[/yellow]")
        return

    table = Table(title="Carousel Specs")
    table.add_column("ID", style="dim")
    table.add_column("Brand", style="cyan")
    table.add_column("Topic", style="white")
    table.add_column("Goal", style="green")
    table.add_column("Status", style="yellow")
    table.add_column("Created", style="dim")

    for spec in specs:
        table.add_row(
            spec["id"][:8] + "...",
            spec["brand"],
            spec["topic"][:30] + "..." if len(spec["topic"]) > 30 else spec["topic"],
            spec["goal"],
            spec["status"],
            spec["created_at"][:10]
        )

    console.print(table)


@app.command()
def show(
    spec_id: str = typer.Argument(..., help="Spec ID (partial match supported)")
):
    """Show details of a specific carousel spec."""
    storage = get_storage()

    # Try to find spec by partial ID
    specs = storage.list_specs(limit=100)
    matching = [s for s in specs if s["id"].startswith(spec_id)]

    if not matching:
        console.print(f"[red]No spec found matching: {spec_id}[/red]")
        raise typer.Exit(1)

    if len(matching) > 1:
        console.print(f"[yellow]Multiple specs match '{spec_id}':[/yellow]")
        for s in matching:
            console.print(f"  - {s['id']}")
        raise typer.Exit(1)

    spec = storage.get(matching[0]["id"])
    if not spec:
        console.print(f"[red]Spec file not found for: {matching[0]['id']}[/red]")
        raise typer.Exit(1)

    # Display full spec
    console.print(Panel(f"[bold]{spec.topic}[/bold]", title=f"Carousel Spec: {spec.id[:8]}..."))

    console.print(f"\n[bold]Brand:[/bold] {spec.brand.value}")
    console.print(f"[bold]Goal:[/bold] {spec.goal.value}")
    console.print(f"[bold]Editor:[/bold] {spec.editor.value}")

    console.print("\n[bold]Slides:[/bold]")
    for slide in spec.slides:
        console.print(Panel(
            f"[cyan bold]{slide.headline}[/cyan bold]\n\n{slide.body}"
            + (f"\n\n[dim]Note: {slide.note}[/dim]" if slide.note else ""),
            title=f"Slide {slide.index + 1}"
        ))

    console.print(f"\n[bold]Caption:[/bold]\n{spec.caption}")
    console.print(f"\n[bold]CTA:[/bold] {spec.cta}")
    console.print(f"\n[bold]Hashtags:[/bold] {' '.join(spec.hashtags)}")

    console.print("\n[bold]Template Config:[/bold]")
    console.print(f"  Page: {spec.template.page_name}")
    console.print(f"  Template: {spec.template.template_node_name or spec.template.component_key}")

    # Show JSON option
    console.print("\n[dim]Use 'show --json' to see full JSON[/dim]")


@app.command()
def show_json(
    spec_id: str = typer.Argument(..., help="Spec ID")
):
    """Show full JSON of a carousel spec."""
    storage = get_storage()
    specs = storage.list_specs(limit=100)
    matching = [s for s in specs if s["id"].startswith(spec_id)]

    if not matching:
        console.print(f"[red]No spec found matching: {spec_id}[/red]")
        raise typer.Exit(1)

    spec = storage.get(matching[0]["id"])
    if not spec:
        console.print(f"[red]Spec file not found[/red]")
        raise typer.Exit(1)

    json_str = json.dumps(spec.to_json_safe(), indent=2, ensure_ascii=False)
    syntax = Syntax(json_str, "json", theme="monokai")
    console.print(syntax)


@app.command()
def publish(
    spec_id: str = typer.Argument(..., help="Spec ID to publish"),
    offline: bool = typer.Option(False, "--offline", help="Offline mode (mock)")
):
    """Publish a spec to the Figma bridge."""

    async def run():
        storage = get_storage()
        mcp = await get_mcp_client(offline)

        # Find spec
        specs = storage.list_specs(limit=100)
        matching = [s for s in specs if s["id"].startswith(spec_id)]

        if not matching:
            console.print(f"[red]No spec found matching: {spec_id}[/red]")
            raise typer.Exit(1)

        spec = storage.get(matching[0]["id"])
        if not spec:
            console.print(f"[red]Spec file not found[/red]")
            raise typer.Exit(1)

        async with mcp:
            result = await mcp.publish_spec(spec.to_json_safe())
            console.print(f"[green]Published![/green]")
            console.print(f"Spec ID: {result.get('spec_id')}")
            console.print(f"URL: {result.get('url')}")

    asyncio.run(run())


@app.command()
def delete(
    spec_id: str = typer.Argument(..., help="Spec ID to delete"),
    force: bool = typer.Option(False, "--force", "-f", help="Skip confirmation")
):
    """Delete a carousel spec."""
    storage = get_storage()

    specs = storage.list_specs(limit=100)
    matching = [s for s in specs if s["id"].startswith(spec_id)]

    if not matching:
        console.print(f"[red]No spec found matching: {spec_id}[/red]")
        raise typer.Exit(1)

    full_id = matching[0]["id"]

    if not force:
        confirm = typer.confirm(f"Delete spec {full_id}?")
        if not confirm:
            raise typer.Exit(0)

    if storage.delete(full_id):
        console.print(f"[green]Deleted: {full_id}[/green]")
    else:
        console.print(f"[red]Failed to delete: {full_id}[/red]")


@app.command()
def serve_bridge(
    port: int = typer.Option(7337, "--port", "-p", help="Port to run on")
):
    """Start the Figma bridge server."""
    console.print(f"[yellow]Starting Figma bridge on port {port}...[/yellow]")
    console.print("[dim]Use Ctrl+C to stop[/dim]")

    # Import and run the bridge server
    import subprocess
    bridge_path = Path(__file__).parent.parent.parent / "mcp_servers" / "figma_bridge_server" / "server.py"

    if not bridge_path.exists():
        console.print(f"[red]Bridge server not found at: {bridge_path}[/red]")
        raise typer.Exit(1)

    subprocess.run([sys.executable, str(bridge_path), "--port", str(port)])


def main():
    """Main entry point."""
    app()


if __name__ == "__main__":
    main()
