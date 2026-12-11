"""Dados de demonstração para desenvolvimento local (NUNCA em produção).

Cria um administrador da plataforma e um produtor (titular) com fazenda e câmeras, para
navegar pelo app sem cadastro manual. Senhas fixas e públicas: só servem para dev.
"""

DEMO_PASSWORD = "VigiaFogo@2026"

DEMO_ADMIN = {"email": "admin@vigiafogo.dev", "name": "Administrador"}

DEMO_PRODUCER = {
    "email": "lucas@vigiafogo.dev",
    "name": "Lucas",
    "plan_code": "medium",
    "farm": {
        "name": "Fazenda Primavera",
        "description": "Fazenda de demonstração (Chapada dos Guimarães, MT).",
        "latitude": -15.4605,
        "longitude": -55.7496,
    },
    "cameras": [
        {
            "name": "Câmera 01 - Sede",
            "camera_type": "ptz",
            "lat": -15.4580,
            "lon": -55.7530,
            "heading": 90,
        },
        {
            "name": "Câmera 02 - Talhão Leste",
            "camera_type": "fixed",
            "lat": -15.4610,
            "lon": -55.7440,
            "heading": 45,
        },
        {
            "name": "Câmera 03 - Talhão Norte",
            "camera_type": "thermal",
            "lat": -15.4550,
            "lon": -55.7480,
            "heading": 0,
        },
        {
            "name": "Câmera 04 - Reserva",
            "camera_type": "fixed",
            "lat": -15.4650,
            "lon": -55.7510,
            "heading": 200,
        },
    ],
}
