"""Comandos de consola (`flask <comando>`)."""

import click

from app.services.huella import recalcular_huella
from app.services.seguimiento_metas import recalcular_metas
from app.services.recomendaciones import precargar_recomendaciones


def register_cli(app):
    @app.cli.command("precargar-recomendaciones")
    def _precargar():
        """RF19: carga el catálogo base de buenas prácticas (no duplica)."""
        insertadas, omitidas = precargar_recomendaciones()
        click.echo(f"Recomendaciones insertadas: {insertadas}")
        if omitidas:
            click.echo("Omitidas (no hay un recurso de ese rubro en cat_recurso_residuo): " + "; ".join(omitidas))

    @app.cli.command("recalcular-huella")
    @click.option("--periodo", type=int, default=None, help="id_periodo (si se omite, todos)")
    def _recalcular(periodo):
        """RF14: recalcula la huella de carbono (p. ej. tras cambiar un factor de emisión)."""
        click.echo(f"Registros recalculados: {recalcular_huella(periodo)}")

    @app.cli.command("recalcular-metas")
    @click.option("--periodo", type=int, default=None, help="id_periodo base u objetivo (si se omite, todas)")
    def _recalcular_metas(periodo):
        """RF18: recalcula avance y semáforo de las metas (p. ej. las creadas antes de RF18)."""
        click.echo(f"Metas revisadas: {recalcular_metas(periodo)}")
