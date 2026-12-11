"""Catálogo de planos (conforme o protótipo do app: "Escolha o plano ideal").

A carga só cria planos cujo `code` ainda não existe. Para reescrever os existentes com estes
valores, use `python -m vigiafogo.cli seed-plans --sync`.

- price_cents: centavos (9900 = R$ 99,00). PREÇOS PROVISÓRIOS: o protótipo não mostra valores.
- icon: nome de ícone da biblioteca Lucide/Material Community (sprout, tractor, crown, handshake)
- max_*: None = ilimitado
- contact_only: plano consultivo; o app mostra "Falar com um especialista" em vez de contratar
"""

DEFAULT_PLANS: list[dict] = [
    {
        "code": "standard",
        "name": "Standard",
        "description": "Monitoramento essencial para pequenas áreas.",
        "icon": "sprout",
        "price_cents": 9900,
        "currency": "BRL",
        "billing_period": "monthly",
        "trial_days": 14,
        "max_farms": 1,
        "max_cameras": 4,
        "max_collaborators": 2,
        "features": ["Até 4 câmeras", "IA de detecção", "Alertas em tempo real"],
        "sort_order": 10,
    },
    {
        "code": "medium",
        "name": "Medium",
        "description": "Mais cobertura e recursos para propriedades em expansão.",
        "icon": "tractor",
        "price_cents": 24900,
        "currency": "BRL",
        "billing_period": "monthly",
        "trial_days": 14,
        "max_farms": 3,
        "max_cameras": 12,
        "max_collaborators": 10,
        "features": ["Até 12 câmeras", "Relatórios e histórico", "Suporte prioritário"],
        "is_highlighted": True,
        "sort_order": 20,
    },
    {
        "code": "premium",
        "name": "Premium",
        "description": "Cobertura completa, alta performance e integrações avançadas.",
        "icon": "crown",
        "price_cents": 59900,
        "currency": "BRL",
        "billing_period": "monthly",
        "trial_days": 14,
        "max_farms": 10,
        "max_cameras": None,
        "max_collaborators": None,
        "features": ["Câmeras ilimitadas*", "Análise avançada por IA", "Integração e APIs"],
        "sort_order": 30,
    },
    {
        "code": "envolve",
        "name": "Envolve",
        "description": "Solução personalizada, com consultoria técnica e projeto sob medida.",
        "icon": "handshake",
        "price_cents": 0,
        "currency": "BRL",
        "billing_period": "monthly",
        "trial_days": 0,
        "max_farms": None,
        "max_cameras": None,
        "max_collaborators": None,
        "features": ["Diagnóstico da área", "Projeto personalizado", "Acompanhamento dedicado"],
        "contact_only": True,
        "sort_order": 40,
    },
]
