-- Idempotent seed data for the public catalogue workshops (all 14 pilot studios),
-- showcase items, and initial rate vs. custom_est offerings.
BEGIN;

INSERT INTO makers (id, owner_uid, display_name, craft, locality, services, bio, capabilities)
VALUES
    (
        'wood',
        NULL,
        'Kotte Wood Studio',
        'Woodwork',
        'Kotte',
        'Timber displays, fitted shelving, and wooden rails',
        'Small timber displays and fitted shelving for shops and cafés.',
        '{"skill": "Woodwork", "material": "wood", "unit": "piece", "available_units": 8, "lead_days": 10, "unit_price_lkr": 15000}'::jsonb
    ),
    (
        'paint',
        NULL,
        'Brush House',
        'Painting',
        'Colombo 05',
        'Hand-painted signs, illustrated wooden panels, and wall murals',
        'Hand-painted signs, illustrated panels and wall art.',
        '{"skill": "Painting", "material": "acrylic", "unit": "piece", "available_units": 5, "lead_days": 7, "unit_price_lkr": 14000}'::jsonb
    ),
    (
        'forge',
        NULL,
        'Kelani Metal Studio',
        'Metalwork',
        'Kelaniya',
        'Custom mounts, welded steel supports, and display frames',
        'Custom mounts and display frames.',
        '{"skill": "Metalwork", "material": "steel", "unit": "piece", "available_units": 10, "lead_days": 10, "unit_price_lkr": 18000}'::jsonb
    ),
    (
        'cast',
        NULL,
        'Form Studio',
        'Sculpture',
        'Dehiwala',
        'Resin casting, sculptural inlays, and decorative objects',
        'Small decorative objects and commissioned figures.',
        '{"skill": "Resin casting", "material": "epoxy resin", "unit": "piece", "available_units": 6, "lead_days": 14, "unit_price_lkr": 22000}'::jsonb
    ),
    (
        'wood-display',
        NULL,
        'Dehiwala Timber Works',
        'Woodwork',
        'Dehiwala',
        'Cut mahogany display stands and modular counter risers for cafés',
        'Cut mahogany display stands and modular counter risers for cafés.',
        '{"skill": "Woodwork", "material": "wood", "unit": "stand", "available_units": 25, "lead_days": 11, "unit_price_lkr": 2400}'::jsonb
    ),
    (
        'cafe-clay',
        NULL,
        'Nawala Clay & Signworks',
        'Painting',
        'Nawala',
        'Hand-painted ceramic accent tiles and bespoke café wall plaques',
        'Hand-painted ceramic accent tiles and bespoke café wall plaques.',
        '{"skill": "Painting", "material": "ceramic", "unit": "tile", "available_units": 40, "lead_days": 12, "unit_price_lkr": 950}'::jsonb
    ),
    (
        'maker-x',
        NULL,
        'Loom Lane',
        'Sewing',
        'Nugegoda',
        'Small-batch cotton bags, aprons, and stitched canvas accessories',
        'Cotton bags and aprons made in small batches.',
        '{"skill": "sewing", "material": "cotton", "unit": "bag", "available_units": 120, "lead_days": 12, "unit_price_lkr": 650}'::jsonb
    ),
    (
        'maker-y',
        NULL,
        'Taprobane Stitch',
        'Sewing',
        'Maharagama',
        'Plain cotton shopping bags and batch textile runs',
        'Overflow and batch sewing for plain cotton shopping bags and market totes.',
        '{"skill": "sewing", "material": "cotton", "unit": "bag", "available_units": 80, "lead_days": 14, "unit_price_lkr": 700}'::jsonb
    ),
    (
        'textile-apron',
        NULL,
        'Wellawatte Stitch Co.',
        'Sewing',
        'Colombo 06',
        'Heavyweight stitched canvas aprons and café staff uniforms',
        'Heavyweight stitched canvas aprons and café staff uniforms.',
        '{"skill": "sewing", "material": "canvas", "unit": "apron", "available_units": 45, "lead_days": 9, "unit_price_lkr": 1850}'::jsonb
    ),
    (
        'textile-unconfirmed',
        NULL,
        'Moratuwa Tailors',
        'Sewing',
        'Moratuwa',
        'Custom cotton pouches and sewn event packaging',
        'Custom cotton pouches and sewn event packaging.',
        '{"skill": "sewing", "material": "cotton", "unit": "bag", "available_units": null, "lead_days": null, "unit_price_lkr": null}'::jsonb
    ),
    (
        'ornament-brass',
        NULL,
        'Pettah Brass Craft',
        'Metalwork',
        'Colombo 11',
        'Handmade forged brass event ornaments and commemorative medallions',
        'Handmade forged brass event ornaments and commemorative tags.',
        '{"skill": "Metalwork", "material": "brass", "unit": "piece", "available_units": 60, "lead_days": 10, "unit_price_lkr": 1100}'::jsonb
    ),
    (
        'craft-gift',
        NULL,
        'Borella Paper & Brush',
        'Arts and crafts',
        'Colombo 08',
        'Hand-painted wooden gift boxes and botanical illustrations',
        'Hand-painted gift boxes and botanical illustrations on wood.',
        '{"skill": "Painting", "material": "wood", "unit": "piece", "available_units": 30, "lead_days": 8, "unit_price_lkr": 1600}'::jsonb
    ),
    (
        'metal-ornament',
        NULL,
        'Kandy Road Metalcraft',
        'Metalwork',
        'Kadawatha',
        'Custom welded steel frames and architectural metalwork arches',
        'Custom welded steel frames and architectural metalwork arches.',
        '{"skill": "Metalwork", "material": "steel", "unit": "piece", "available_units": 15, "lead_days": 12, "unit_price_lkr": 16500}'::jsonb
    ),
    (
        'textile-linen',
        NULL,
        'Mount Lavinia Looms',
        'Sewing',
        'Mount Lavinia',
        'Small-batch sewing of plain cotton totes and shopping bags',
        'Small-batch sewing of plain cotton totes and shopping bags.',
        '{"skill": "sewing", "material": "cotton", "unit": "bag", "available_units": 90, "lead_days": 13, "unit_price_lkr": 680}'::jsonb
    )
ON CONFLICT (id) DO UPDATE SET
    display_name = EXCLUDED.display_name,
    craft = EXCLUDED.craft,
    locality = EXCLUDED.locality,
    services = EXCLUDED.services,
    bio = EXCLUDED.bio,
    capabilities = EXCLUDED.capabilities,
    updated_at = now();

INSERT INTO portfolio_items (id, maker_id, kind, title, description)
VALUES
    ('rail', 'wood', 'Product', 'Oak display rail', 'A slim wooden rail with pegs for rotating prints.'),
    ('shelf', 'wood', 'Project', 'Café wall shelving', 'Made-to-measure shelves for a narrow café wall.'),
    ('sign', 'paint', 'Product', 'Painted menu board', 'Hand lettering and a painted finish on a wooden board.'),
    ('mural', 'paint', 'Project', 'Botanical wall mural', 'A plant illustration scaled to a café entrance.'),
    ('frame', 'forge', 'Project', 'Steel display frame', 'Welded steel supports for a freestanding exhibition piece.'),
    ('inlay', 'cast', 'Project', 'Translucent river inlay', 'Cast pigmented epoxy resin into a carved channel for a commissioned sculpture.'),
    ('timber-stand', 'wood-display', 'Product', 'Cut wooden display stands', 'Precision woodwork stands cut from seasoned timber for bakery counters.'),
    ('clay-tiles', 'cafe-clay', 'Project', 'Hand-painted café wall tiles', 'Botanical painted wall art tiles fired for indoor café installations.'),
    ('sample-x', 'maker-x', 'Product', 'Cotton tote bag', 'Reinforced handles and plain cotton fabric.'),
    ('batch', 'maker-x', 'Project', 'Market tote batch', 'A repeat sewn run of cotton bags with stitched seams for a weekend market.'),
    ('sample-y', 'maker-y', 'Product', 'Plain cotton shopping bags', 'Clean stitched cotton shopping bags ready for medium batch runs.'),
    ('apron-canvas', 'textile-apron', 'Product', 'Barista canvas apron', 'Double-stitched canvas apron with reinforced pocket seams.'),
    ('cotton-drawstring', 'textile-unconfirmed', 'Project', 'Cotton drawstring pouches', 'Sewn unbleached cotton pouches for boutique retail packaging.'),
    ('brass-ornament', 'ornament-brass', 'Product', 'Forged brass event ornament', 'Hand-forged brass medallion finished for corporate gifting.'),
    ('painted-gift', 'craft-gift', 'Product', 'Hand-painted wooden keepsake box', 'Small wooden gift box with hand-painted floral motif.'),
    ('steel-arch', 'metal-ornament', 'Project', 'Welded steel garden arch', 'Custom welded metal fabrication for indoor and patio installations.'),
    ('linen-tote', 'textile-linen', 'Product', 'Sewn cotton market tote', 'Small-batch sewing of sturdy cotton totes with reinforced handles.')
ON CONFLICT (id) DO UPDATE SET
    maker_id = EXCLUDED.maker_id,
    kind = EXCLUDED.kind,
    title = EXCLUDED.title,
    description = EXCLUDED.description;

INSERT INTO maker_offerings (
    offering_id, maker_id, title, offering_kind, skill, material, unit,
    daily_rate, available_units, lead_days_min, lead_days_max, unit_price_lkr, est_note
)
VALUES
    ('off-wood-custom', 'wood', 'Custom fitted café shelving & timber rails', 'custom_est', 'Woodwork', 'wood', 'piece', NULL, 8, 7, 14, 15000, 'Lead time varies with wall fitting and timber finish.'),
    ('off-paint-custom', 'paint', 'Custom botanical wall murals & menu signs', 'custom_est', 'Painting', 'acrylic', 'piece', NULL, 5, 5, 10, 14000, 'Estimated around wall prep and drying coats.'),
    ('off-forge-custom', 'forge', 'Welded steel display frames & mounts', 'custom_est', 'Metalwork', 'steel', 'piece', NULL, 10, 7, 14, 18000, 'Depends on weld joints and powder-coat cure window.'),
    ('off-cast-custom', 'cast', 'Pigmented epoxy resin inlays & custom figures', 'custom_est', 'Resin casting', 'epoxy resin', 'piece', NULL, 6, 10, 18, 22000, 'Includes mold curing and multi-pour finishing.'),
    ('off-wood-display-rate', 'wood-display', 'Modular mahogany counter display stands', 'rate', 'Woodwork', 'wood', 'stand', 3, 25, 4, 11, 2400, 'Approx. 3 stands/day from seasoned stock.'),
    ('off-cafe-clay-rate', 'cafe-clay', 'Hand-painted ceramic café wall tiles', 'rate', 'Painting', 'ceramic', 'tile', 4, 40, 5, 12, 950, 'Kiln batches of roughly 4 painted tiles/day.'),
    ('off-maker-x-rate', 'maker-x', 'Cotton tote bag batch sewing', 'rate', 'sewing', 'cotton', 'bag', 10, 120, 3, 12, 650, 'Approx. 10 cotton totes/day up to 120 bags per run.'),
    ('off-maker-y-rate', 'maker-y', 'Overflow cotton shopping bag batch', 'rate', 'sewing', 'cotton', 'bag', 8, 80, 4, 14, 700, 'Approx. 8 plain cotton bags/day.'),
    ('off-textile-apron-rate', 'textile-apron', 'Double-stitched canvas café aprons', 'rate', 'sewing', 'canvas', 'apron', 5, 45, 3, 9, 1850, 'Approx. 5 aprons/day.'),
    ('off-textile-unconfirmed-est', 'textile-unconfirmed', 'Custom sewn cotton pouches (est on spec)', 'custom_est', 'sewing', 'cotton', 'bag', NULL, NULL, 7, 18, NULL, 'Confirm stitching spec, batch count, and fabric grade for quote.'),
    ('off-ornament-brass-rate', 'ornament-brass', 'Forged brass event medallions', 'rate', 'Metalwork', 'brass', 'piece', 6, 60, 4, 10, 1100, 'Approx. 6 forged ornaments/day.'),
    ('off-craft-gift-rate', 'craft-gift', 'Hand-painted wooden keepsake boxes', 'rate', 'Painting', 'wood', 'piece', 4, 30, 3, 8, 1600, 'Approx. 4 painted boxes/day.'),
    ('off-metal-ornament-custom', 'metal-ornament', 'Custom welded steel architectural frames', 'custom_est', 'Metalwork', 'steel', 'piece', NULL, 15, 8, 15, 16500, 'Estimated based on span and site anchor requirements.'),
    ('off-textile-linen-rate', 'textile-linen', 'Small-batch sewn cotton market totes', 'rate', 'sewing', 'cotton', 'bag', 10, 90, 4, 13, 680, 'Approx. 10 sewn totes/day.')
ON CONFLICT (offering_id) DO UPDATE SET
    maker_id = EXCLUDED.maker_id,
    title = EXCLUDED.title,
    offering_kind = EXCLUDED.offering_kind,
    skill = EXCLUDED.skill,
    material = EXCLUDED.material,
    unit = EXCLUDED.unit,
    daily_rate = EXCLUDED.daily_rate,
    available_units = EXCLUDED.available_units,
    lead_days_min = EXCLUDED.lead_days_min,
    lead_days_max = EXCLUDED.lead_days_max,
    unit_price_lkr = EXCLUDED.unit_price_lkr,
    est_note = EXCLUDED.est_note;

COMMIT;
