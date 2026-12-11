"""Comandos administrativos.

python -m vigiafogo.cli seed-plans [--sync]
python -m vigiafogo.cli make-admin <email>
python -m vigiafogo.cli seed-demo
"""

import argparse
import sys

from vigiafogo.config.container import Container, build_container
from vigiafogo.config.default_plans import DEFAULT_PLANS
from vigiafogo.config.demo_data import DEMO_ADMIN, DEMO_PASSWORD, DEMO_PRODUCER
from vigiafogo.config.settings import get_settings
from vigiafogo.domain.errors import DomainError, EmailAlreadyRegistered


def _ensure_user(container: Container, email: str, name: str, plan_code: str | None = None):
    try:
        container.register_user().execute(
            email=email, name=name, password=DEMO_PASSWORD, plan_code=plan_code
        )
        print(f"  usuário criado: {email}")
    except EmailAlreadyRegistered:
        print(f"  usuário já existia: {email}")
    with container.auth.uow_factory() as uow:
        return uow.users.get_by_email(email)


def seed_demo(container: Container) -> None:
    if container.settings.environment == "production":
        raise SystemExit("seed-demo é só para desenvolvimento.")

    print("Administrador:")
    _ensure_user(container, DEMO_ADMIN["email"], DEMO_ADMIN["name"])
    container.promote_to_admin().execute(email=DEMO_ADMIN["email"])

    print("Produtor:")
    producer = _ensure_user(
        container, DEMO_PRODUCER["email"], DEMO_PRODUCER["name"], DEMO_PRODUCER["plan_code"]
    )
    farm_data = DEMO_PRODUCER["farm"]
    farms = container.list_my_farms().execute(actor=producer)
    farm = next((v.farm for v in farms if v.farm.name == farm_data["name"]), None)
    if farm is None:
        farm = container.create_farm().execute(actor=producer, data=farm_data).farm
        for cam in DEMO_PRODUCER["cameras"]:
            container.create_camera().execute(
                actor=producer,
                farm_id=farm.id,
                data={
                    "name": cam["name"],
                    "camera_type": cam["camera_type"],
                    "stream_url": "rtsp://demo.vigiafogo.local:554/stream",
                    "latitude": cam["lat"],
                    "longitude": cam["lon"],
                    "heading_degrees": cam["heading"],
                    "field_of_view_degrees": 90,
                },
            )
        print(f"  fazenda criada: {farm.name} ({len(DEMO_PRODUCER['cameras'])} câmeras)")
    else:
        print(f"  fazenda já existia: {farm.name}")

    print(f"\nSenha de ambos: {DEMO_PASSWORD}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="vigiafogo")
    commands = parser.add_subparsers(dest="command", required=True)
    seed = commands.add_parser("seed-plans", help="Cria os planos padrão que ainda não existem")
    seed.add_argument(
        "--sync",
        action="store_true",
        help="Também reescreve os planos existentes com os valores do catálogo",
    )
    make_admin = commands.add_parser("make-admin", help="Dá papel de administrador a um usuário")
    make_admin.add_argument("email")
    commands.add_parser("seed-demo", help="Cria admin e produtor de demonstração (só dev)")
    args = parser.parse_args(argv)

    container = build_container(get_settings())
    try:
        if args.command == "seed-plans":
            changed = container.seed_plans().execute(DEFAULT_PLANS, sync=args.sync)
            verb = "sincronizados/criados" if args.sync else "criados"
            print(f"Planos {verb}: {', '.join(changed) if changed else 'nenhum'}")
        elif args.command == "make-admin":
            user = container.promote_to_admin().execute(email=args.email)
            print(f"{user.email} agora é administrador.")
        elif args.command == "seed-demo":
            seed_demo(container)
    except DomainError as exc:
        print(f"Erro: {exc.message}", file=sys.stderr)
        return 1
    finally:
        container.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
