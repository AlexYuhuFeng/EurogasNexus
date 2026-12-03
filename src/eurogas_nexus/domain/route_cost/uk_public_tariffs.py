"""Published UK National Gas tariff rows for operator-invoked DB seeding.

Rows are sourced from the National Gas Transmission Notice of Gas Transmission
Transportation Charges, Issue 1.0, issued 31 July 2025, effective 1 October
2025. They are not a runtime fallback; the operator seed script writes these
published rows into PostgreSQL for local UK NTS route-cost validation.
"""

# ruff: noqa: E501

from __future__ import annotations

import re
from datetime import date

from eurogas_nexus.domain.route_cost.enums import (
    CapacityProduct,
    Firmness,
    TariffDirection,
    TariffStatus,
)
from eurogas_nexus.domain.route_cost.tariff_models import CapacityTariff
from eurogas_nexus.domain.route_cost.uk_rules import NATIONAL_GAS_TARIFF_URL

DOCUMENT_ID = "uk_ng_nts_transportation_charges_oct_2025"
DOCUMENT_REF = (
    "National Gas Transmission Notice of Gas Transmission Transportation Charges "
    "Issue 1.0 issued 31 July 2025"
)
GAS_YEARS = ("2025/26", "2026/27", "2027/28", "2028/29", "2029/30")
STATUSES = ("FINAL", "INDICATIVE", "INDICATIVE", "INDICATIVE", "INDICATIVE")

ENTRY_TARIFF_ROWS = (
    ('Bacton', 'Beach Terminal', (0.1086, 0.1157, 0.1227, 0.1101, 0.1176), 12),
    ('Barrow', 'Beach Terminal', (0.1086, 0.1157, 0.1227, 0.1101, 0.1176), 12),
    ('Easington', 'Beach Terminal', (0.1086, 0.1157, 0.1227, 0.1101, 0.1176), 12),
    ('Isle of Grain', 'LNG Importation Terminal', (0.1086, 0.1157, 0.1227, 0.1101, 0.1176), 12),
    ('Milford Haven', 'LNG Importation Terminal', (0.1086, 0.1157, 0.1227, 0.1101, 0.1176), 12),
    ('St Fergus', 'Beach Terminal', (0.1086, 0.1157, 0.1227, 0.1101, 0.1176), 12),
    ('Teesside', 'Beach Terminal', (0.1086, 0.1157, 0.1227, 0.1101, 0.1176), 12),
    ('Theddlethorpe', 'Beach Terminal', (0.1086, 0.1157, 0.1227, 0.1101, 0.1176), 12),
    ('Burton Point', 'Onshore Field', (0.1086, 0.1157, 0.1227, 0.1101, 0.1176), 12),
    ('Canonbie', 'Onshore Field', (0.1086, 0.1157, 0.1227, 0.1101, 0.1176), 12),
    ('Hatfield Moor (onshore)', 'Onshore Field', (0.1086, 0.1157, 0.1227, 0.1101, 0.1176), 12),
    ('Wytch Farm', 'Onshore Field', (0.1086, 0.1157, 0.1227, 0.1101, 0.1176), 12),
    ('Brigg AGI', 'Onshore Field', (0.1086, 0.1157, 0.1227, 0.1101, 0.1176), 12),
    ('Barton Stacey', 'Storage Site', (0.0217, 0.0231, 0.0245, 0.022, 0.0235), 12),
    ('Caythorpe', 'Storage Site', (0.0217, 0.0231, 0.0245, 0.022, 0.0235), 12),
    ('Cheshire', 'Storage Site', (0.0217, 0.0231, 0.0245, 0.022, 0.0235), 12),
    ('Dynevor Arms', 'Storage Site', (0.0217, 0.0231, 0.0245, 0.022, 0.0235), 12),
    ('Fleetwood', 'Storage Site', (0.0217, 0.0231, 0.0245, 0.022, 0.0235), 12),
    ('Garton', 'Storage Site', (0.0217, 0.0231, 0.0245, 0.022, 0.0235), 12),
    ('Glenmavis', 'Storage Site', (0.0217, 0.0231, 0.0245, 0.022, 0.0235), 12),
    ('Hatfield Moor (storage)', 'Storage Site', (0.0217, 0.0231, 0.0245, 0.022, 0.0235), 12),
    ('Hole House Farm', 'Storage Site', (0.0217, 0.0231, 0.0245, 0.022, 0.0235), 12),
    ('Hornsea', 'Storage Site', (0.0217, 0.0231, 0.0245, 0.022, 0.0235), 12),
    ('Partington', 'Storage Site', (0.0217, 0.0231, 0.0245, 0.022, 0.0235), 12),
    ('Rough Storage', 'Storage Site', (0.0217, 0.0231, 0.0245, 0.022, 0.0235), 12),
    ('Avonmouth', 'Storage Site', (0.0217, 0.0231, 0.0245, 0.022, 0.0235), 12),
    ('Murrow', 'Biomethane Plant', (0.1086, 0.1157, 0.1227, 0.1101, 0.1176), 12),
    ('Glentham Bio Methane', 'Biomethane Plant', (0.1086, 0.1157, 0.1227, 0.1101, 0.1176), 12),
)

EXIT_TARIFF_ROWS = (
    ('Bacton', 'GDN (EA)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 15),
    ('Brisley', 'GDN (EA)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 15),
    ('Cambridge', 'GDN (EA)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 15),
    ('Peterborough Eye (Tee)', 'GDN (EA)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 15),
    ('Great Wilbraham', 'GDN (EA)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 15),
    ('Matching Green', 'GDN (EA)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 15),
    ('Roudham Heath', 'GDN (EA)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 15),
    ('Royston', 'GDN (EA)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 15),
    ('West Winch', 'GDN (EA)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 15),
    ('Whitwell', 'GDN (EA)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 15),
    ('Yelverton', 'GDN (EA)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 15),
    ('Alrewas (EM)', 'GDN (EM)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 15),
    ('Blaby', 'GDN (EM)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 15),
    ('Blyborough', 'GDN (EM)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 15),
    ('Caldecott', 'GDN (EM)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 15),
    ('Drointon', 'GDN (EM)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 15),
    ('Gosberton', 'GDN (EM)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 15),
    ('Kirkstead', 'GDN (EM)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 15),
    ('Market Harborough', 'GDN (EM)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 15),
    ('Silk Willoughby', 'GDN (EM)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 15),
    ('Sutton Bridge', 'GDN (EM)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 15),
    ('Thornton Curtis (DN)', 'GDN (EM)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 15),
    ('Tur Langton', 'GDN (EM)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 15),
    ('Walesby', 'GDN (EM)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 15),
    ('Asselby', 'GDN (NE)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 15),
    ('Baldersby', 'GDN (NE)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 15),
    ('Burley Bank', 'GDN (NE)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 16),
    ('Ganstead', 'GDN (NE)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 16),
    ('Pannal', 'GDN (NE)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 16),
    ('Paull', 'GDN (NE)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 16),
    ('Pickering', 'GDN (NE)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 16),
    ('Rawcliffe', 'GDN (NE)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 16),
    ('Towton', 'GDN (NE)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 16),
    ('Bishop Auckland', 'GDN (NO)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 16),
    ('Coldstream', 'GDN (NO)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 16),
    ('Corbridge', 'GDN (NO)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 16),
    ('Cowpen Bewley', 'GDN (NO)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 16),
    ('Elton', 'GDN (NO)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 16),
    ('Guyzance', 'GDN (NO)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 16),
    ('Humbleton', 'GDN (NO)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 16),
    ('Keld', 'GDN (NO)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 16),
    ('Little Burdon', 'GDN (NO)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 16),
    ('Melkinthorpe', 'GDN (NO)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 16),
    ('Saltwick Pressure Controlled', 'GDN (NO)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 16),
    ('Saltwick Volumetric Controlled', 'GDN (NO)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 16),
    ('Thrintoft', 'GDN (NO)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 16),
    ('Towlaw', 'GDN (NO)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 16),
    ('Wetheral', 'GDN (NO)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 16),
    ('Horndon', 'GDN (NT)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 16),
    ('Luxborough Lane', 'GDN (NT)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 16),
    ('Peters Green', 'GDN (NT)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 16),
    ('Peters Green South Mimms', 'GDN (NT)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 17),
    ('Winkfield (NT)', 'GDN (NT)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 17),
    ('Audley (NW)', 'GDN (NW)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 17),
    ('Blackrod', 'GDN (NW)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 17),
    ('Ecclestone', 'GDN (NW)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 17),
    ('Holmes Chapel', 'GDN (NW)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 17),
    ('Lupton', 'GDN (NW)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 17),
    ('Malpas', 'GDN (NW)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 17),
    ('Mickle Trafford', 'GDN (NW)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 17),
    ('Partington', 'GDN (NW)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 17),
    ('Samlesbury', 'GDN (NW)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 17),
    ('Warburton', 'GDN (NW)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 17),
    ('Weston Point', 'GDN (NW)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 17),
    ('Aberdeen', 'GDN (SC)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 17),
    ('Armadale', 'GDN (SC)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 17),
    ('Balgray', 'GDN (SC)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 17),
    ('Bathgate', 'GDN (SC)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 17),
    ('Broxburn', 'GDN (SC)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 17),
    ('Burnhervie', 'GDN (SC)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 17),
    ('Careston', 'GDN (SC)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 17),
    ('Drum', 'GDN (SC)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 17),
    ('Glenmavis', 'GDN (SC)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 17),
    ('Hume', 'GDN (SC)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 17),
    ('Kinknockie', 'GDN (SC)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 17),
    ('Langholm', 'GDN (SC)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 17),
    ('Lauderhill', 'GDN (SC)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 17),
    ('Lockerbie', 'GDN (SC)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 18),
    ('Netherhowcleugh', 'GDN (SC)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 18),
    ('Pitcairngreen', 'GDN (SC)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 18),
    ('Soutra', 'GDN (SC)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 18),
    ('St Fergus', 'GDN (SC)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 18),
    ('Stranraer', 'GDN (SC)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 18),
    ('Farningham', 'GDN (SE)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 18),
    ('Farningham B', 'GDN (SE)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 18),
    ('Shorne', 'GDN (SE)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 18),
    ('Tatsfield', 'GDN (SE)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 18),
    ('Winkfield (SE)', 'GDN (SE)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 18),
    ('Braishfield A', 'GDN (SO)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 18),
    ('Braishfield B', 'GDN (SO)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 18),
    ('Crawley Down', 'GDN (SO)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 18),
    ('Hardwick', 'GDN (SO)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 18),
    ('Ipsden', 'GDN (SO)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 18),
    ('Ipsden 2', 'GDN (SO)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 18),
    ('Mappowder', 'GDN (SO)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 18),
    ('Winkfield (SO)', 'GDN (SO)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 18),
    ('Aylesbeare', 'GDN (SW)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 18),
    ('Lyneham (Choakford)', 'GDN (SW)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 18),
    ('Cirencester', 'GDN (SW)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 18),
    ('Coffinswell', 'GDN (SW)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 18),
    ('Easton Grey', 'GDN (SW)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 18),
    ('Evesham', 'GDN (SW)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 18),
    ('Fiddington', 'GDN (SW)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 18),
    ('Ilchester', 'GDN (SW)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 18),
    ('Kenn', 'GDN (SW)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 19),
    ('Littleton Drew', 'GDN (SW)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 19),
    ('Pucklechurch', 'GDN (SW)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 19),
    ('Ross (SW)', 'GDN (SW)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 19),
    ('Seabank (DN)', 'GDN (SW)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 19),
    ('Alrewas (WM)', 'GDN (WM)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 19),
    ('Aspley', 'GDN (WM)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 19),
    ('Audley (WM)', 'GDN (WM)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 19),
    ('Austrey', 'GDN (WM)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 19),
    ('Leamington', 'GDN (WM)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 19),
    ('Lower Quinton', 'GDN (WM)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 19),
    ('Milwich', 'GDN (WM)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 19),
    ('Ross (WM)', 'GDN (WM)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 19),
    ('Rugby', 'GDN (WM)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 19),
    ('Shustoke', 'GDN (WM)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 19),
    ('Stratford-upon-Avon', 'GDN (WM)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 19),
    ('Maelor', 'GDN (WN)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 19),
    ('Dowlais', 'GDN (WS)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 19),
    ('Dyffryn Clydach', 'GDN (WS)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 19),
    ('Gilwern', 'GDN (WS)', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 19),
    ('Air Products (Teesside)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 19),
    ('Ferny Knoll (AM Paper)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 19),
    ('Apache (Sage Black Start)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 19),
    ('Tonna (Baglan Bay)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 19),
    ('Barking (Horndon)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 19),
    ('Barrow (Black Start)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 19),
    ('Billingham ICI (Terra Billingham)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 20),
    ('Bishop Auckland (test facility)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 20),
    ('Blackness (BP Grangemouth)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 20),
    ('Kinneil CHP', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 20),
    ('BP Saltend HP', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 20),
    ('Shotwick (Bridgewater Paper)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 20),
    ('Blyborough (Brigg)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 20),
    ('Epping Green (Enfield Energy, aka Brimsdown)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 20),
    ('Brine Field (Teesside) Power Station', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 20),
    ('Pickmere (Winnington Power, aka Brunner Mond)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 20),
    ('Carrington (Partington) Power Station', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 20),
    ('Centrax Industrial', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 20),
    ('Cockenzie Power Station', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 20),
    ('Burton Point (Connahs Quay)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 20),
    ('Caldecott (Corby Power Station)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 20),
    ('Stanford Le Hope (Coryton)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 20),
    ('Coryton 2 (Thames Haven) Power Station', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 20),
    ('Blyborough (Cottam)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 20),
    ('Middle Stoke (Damhead Creek, aka Kingsnorth Power Station)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 20),
    ('Deeside', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 21),
    ('Didcot PS', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 21),
    ('Drakelow Power Station', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 21),
    ('Eggborough PS', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 21),
    ('Enron Billingham', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 21),
    ('Fordoun CNG Station', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 21),
    ('Glasgoforest', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 21),
    ('Goole (Guardian Glass)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 21),
    ('Grain Power Station', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 21),
    ('Grain North Power Station', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 21),
    ('Bacton (Great Yarmouth)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 21),
    ('Hatfield Power Station', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 21),
    ('Hollingsgreen (Hays Chemicals)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 21),
    ('Weston Point (Castner Kelner, aka ICI Runcorn)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 21),
    ('Thornton Curtis (Humber Refinery, aka Immingham)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 21),
    ('Eastoft (Keadby Blackstart)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 21),
    ('Eastoft (Keadby)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 21),
    ('Keadby 2', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 21),
    ('Shellstar (aka Kemira, not Kemira CHP)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 21),
    ('Saddle Bow (Kings Lynn)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 21),
    ('Langage Power Station', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 21),
    ('St. Neots (Little Barford)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 21),
    ('Gowkhall (Longannet)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 22),
    ('Marchwood Power Station', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 22),
    ('Medway (aka Isle of Grain Power Station, NOT Grain Power)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 22),
    ('Murrow Commissioning', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 22),
    ('Upper Neeston (Milford Haven Refinery)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 22),
    ('Palm Paper', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 22),
    ('Blackbridge (Pembroke PS)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 22),
    ('Peterborough (Peterborough Power Station)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 22),
    ('St. Fergus (Peterhead)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 22),
    ('Phillips Petroleum, Teesside', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 22),
    ('Weston Point (Rocksavage)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 22),
    ('Roosecote (Roosecote Power Station)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 22),
    ('Ryehouse', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 22),
    ('Rosehill (Saltend Power Station)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 22),
    ('Sandy Lane (Blackburn CHP, aka Sappi Paper Mill)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 22),
    ('Seabank (Seabank Power Station phase II)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 22),
    ('Abson (Seabank Power Station phase I)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 22),
    ('Seal Sands TGPP', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 22),
    ('Sellafield Power Station', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 22),
    ('Terra Nitrogen (aka ICI, Terra Severnside)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 23),
    ('Harwarden (Shotton, aka Shotton Paper)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 23),
    ('Wragg Marsh (Spalding)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 23),
    ('Spalding 2 (South Holland) Power Station', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 23),
    ('St. Fergus (Shell Blackstart)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 23),
    ('St. Fergus Segal', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 23),
    ('Stallingborough (phase 1 and 2)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 23),
    ('Staythorpe PH1 and PH2', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 23),
    ('Sutton Bridge Power Station', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 23),
    ('Teesside (BASF, aka BASF Teesside)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 23),
    ('Teesside Hydrogen', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 23),
    ('Thornton Curtis (Killingholme)', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 23),
    ('Tilbury Power Station', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 23),
    ('Trafford Power Station', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 23),
    ('West Burton PS', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 23),
    ('Willington Power Station', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 23),
    ('Wyre Power Station', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 23),
    ("Zeneca (ICI Avecia, aka 'Zenica')", 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 23),
    ('Saltholme Power Station', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 23),
    ('Hirwaun Power Station', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 23),
    ('Millbrook OCGT', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 23),
    ('Progress Power', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 24),
    ('Thurrock Power Station', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 24),
    ('Sandbach Power Station', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 24),
    ('Shotton Mill CHP', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 24),
    ('Glentham', 'DC', (0.0299, 0.0348, 0.0359, 0.0379, 0.0392), 24),
    ('Avonmouth Max Refill', 'STORAGE SITE', (0.006, 0.007, 0.0072, 0.0076, 0.0078), 24),
    ('Bacton (Baird)', 'STORAGE SITE', (0.006, 0.007, 0.0072, 0.0076, 0.0078), 24),
    ('Deborah Storage (Bacton)', 'STORAGE SITE', (0.006, 0.007, 0.0072, 0.0076, 0.0078), 24),
    ('Barrow (Bains)', 'STORAGE SITE', (0.006, 0.007, 0.0072, 0.0076, 0.0078), 24),
    ('Barrow (Gateway)', 'STORAGE SITE', (0.006, 0.007, 0.0072, 0.0076, 0.0078), 24),
    ('Barton Stacey Max Refill (Humbly Grove)', 'STORAGE SITE', (0.006, 0.007, 0.0072, 0.0076, 0.0078), 24),
    ('Caythorpe', 'STORAGE SITE', (0.006, 0.007, 0.0072, 0.0076, 0.0078), 24),
    ('Cheshire (Holford)', 'STORAGE SITE', (0.006, 0.007, 0.0072, 0.0076, 0.0078), 24),
    ('Dynevor Max Refill', 'STORAGE SITE', (0.006, 0.007, 0.0072, 0.0076, 0.0078), 24),
    ('Rough Max Refill', 'STORAGE SITE', (0.006, 0.007, 0.0072, 0.0076, 0.0078), 24),
    ('Garton Max Refill (Aldbrough)', 'STORAGE SITE', (0.006, 0.007, 0.0072, 0.0076, 0.0078), 24),
    ('Glenmavis Max Refill', 'STORAGE SITE', (0.006, 0.007, 0.0072, 0.0076, 0.0078), 24),
    ('Hatfield Moor Max Refill', 'STORAGE SITE', (0.006, 0.007, 0.0072, 0.0076, 0.0078), 24),
    ('Hill Top Farm (Hole House Farm)', 'STORAGE SITE', (0.006, 0.007, 0.0072, 0.0076, 0.0078), 24),
    ('Hole House Max Refill', 'STORAGE SITE', (0.006, 0.007, 0.0072, 0.0076, 0.0078), 24),
    ('Hornsea Max Refill', 'STORAGE SITE', (0.006, 0.007, 0.0072, 0.0076, 0.0078), 24),
    ('Partington Max Refill', 'STORAGE SITE', (0.006, 0.007, 0.0072, 0.0076, 0.0078), 24),
    ('Saltfleetby Storage (Theddlethorpe)', 'STORAGE SITE', (0.006, 0.007, 0.0072, 0.0076, 0.0078), 24),
    ('Stublach (Cheshire)', 'STORAGE SITE', (0.006, 0.007, 0.0072, 0.0076, 0.0078), 24),
)


def published_uk_capacity_tariffs() -> list[CapacityTariff]:
    """Return audited public UK National Gas NTS tariff rows.

    返回已审计的英国 National Gas NTS 公开费率行：把入口/出口费率表
    展开为按气体年的 CapacityTariff 记录（2025/26 为 FINAL，其余为
    INDICATIVE，供种子脚本写入 PostgreSQL 做本地路由成本校验）。

    Returns:
        List of CapacityTariff rows (entry + exit, all gas years).
    """

    tariffs: list[CapacityTariff] = []
    for point_name, point_type, values, page in ENTRY_TARIFF_ROWS:
        for gas_year, status, value in zip(GAS_YEARS, STATUSES, values, strict=True):
            tariffs.append(
                _tariff(
                    gas_year=gas_year,
                    point_name=f"{point_name} {point_type}",
                    point_id=_point_id(point_name, point_type),
                    direction="ENTRY",
                    value=value,
                    status=status,
                    source_table="Table 4 Entry Capacity Reserve Prices",
                    page=page,
                )
            )
    for point_name, point_type, values, page in EXIT_TARIFF_ROWS:
        for gas_year, status, value in zip(GAS_YEARS, STATUSES, values, strict=True):
            tariffs.append(
                _tariff(
                    gas_year=gas_year,
                    point_name=f"{point_name} {point_type}",
                    point_id=_point_id(point_name, point_type),
                    direction="EXIT",
                    value=value,
                    status=status,
                    source_table="Table 8 NTS TO Exit (Flat) Capacity Charges",
                    page=page,
                )
            )
    return tariffs


def _tariff(
    *,
    gas_year: str,
    point_name: str,
    point_id: str,
    direction: str,
    value: float,
    status: str,
    source_table: str,
    page: int,
) -> CapacityTariff:
    """Build one CapacityTariff row with provenance and review flags.

    组装单条费率记录：固定 firm-daily 产品、GBP/p/kWh/day 单位、
    10 月 1 日生效、次年 9 月 30 日止；非 FINAL 状态强制 manual_review_required。
    """

    return CapacityTariff(
        tariff_id=(
            f"{point_id}-{direction.lower()}-{gas_year.replace('/', '-')}-"
            "firm-daily"
        ),
        document_id=DOCUMENT_ID,
        country="UK",
        tso="National Gas NTS",
        market_area="NTS",
        gas_year=gas_year,
        point_id=point_id,
        source_point_name=point_name,
        direction=TariffDirection(direction),
        capacity_product=CapacityProduct.DAILY,
        firmness=Firmness.FIRM,
        tariff_value=value,
        currency="GBP",
        unit="p/kWh/day",
        # Each figure is the reserve price for its own gas year: 1 October to 30 September.
        effective_from=date(int(gas_year[:4]), 10, 1),
        effective_to=date(int(gas_year[:4]) + 1, 9, 30),
        tariff_status=TariffStatus(status),
        source_table=source_table,
        source_page=page,
        source_refs=[
            DOCUMENT_REF,
            "National Gas effective from 1 October 2025",
            source_table,
            f"National Gas source URL {NATIONAL_GAS_TARIFF_URL}",
        ],
        manual_review_required=status != "FINAL",
    )


def _point_id(point_name: str, point_type: str) -> str:
    """Slugify (point name + type) into a stable UK NTS point id.

    生成稳定点位 id：小写化并用连字符替换非字母数字字符，前缀 uk-ng-nts-。
    """

    raw = f"{point_name} {point_type}".lower()
    slug = re.sub(r"[^a-z0-9]+", "-", raw).strip("-")
    return f"uk-ng-nts-{slug}"
