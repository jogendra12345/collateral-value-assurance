"""HTTP interface: the FastAPI app (PLT-017).

Every route declares who may call it (CVA-SPEC §4.1); a test checks that the app's
routes are exactly this table. The full authorization matrix test comes with F3.
"""

ROUTES = {
    ("GET", "/healthz"): "anyone, no data",
    ("GET", "/readyz"): "anyone, no data",
    ("GET", "/metrics"): "internal network only",
}
