"""The approved stores. A shop that is not listed here can never appear on the site."""
from .canada_computers import CanadaComputers
from .henrys import Henrys
from .visions import Visions

STORES = {s.slug: s for s in (CanadaComputers(), Visions(), Henrys())}
