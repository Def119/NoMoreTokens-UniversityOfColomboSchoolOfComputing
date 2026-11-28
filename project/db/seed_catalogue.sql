-- Idempotent seed data for the public catalogue workshops and showcase items.
BEGIN;

INSERT INTO makers (id, owner_uid, display_name, craft, locality, services, bio, capabilities)
VALUES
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
        'Overflow and batch sewing for cotton bags and market totes.',
        '{"skill": "sewing", "material": "cotton", "unit": "bag", "available_units": 80, "lead_days": 14, "unit_price_lkr": 700}'::jsonb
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
    ('frame', 'forge', 'Project', 'Steel display frame', 'Welded steel supports for a freestanding exhibition piece.'),
    ('inlay', 'cast', 'Project', 'Translucent river inlay', 'Cast pigmented epoxy resin into a carved channel for a commissioned sculpture.'),
    ('rail', 'wood', 'Product', 'Oak display rail', 'A slim wooden rail with pegs for rotating prints.'),
    ('shelf', 'wood', 'Project', 'Café wall shelving', 'Made-to-measure shelves for a narrow café wall.'),
    ('sign', 'paint', 'Product', 'Painted menu board', 'Hand lettering and a painted finish on a wooden board.'),
    ('mural', 'paint', 'Project', 'Botanical wall mural', 'A plant illustration scaled to a café entrance.'),
    ('sample-x', 'maker-x', 'Product', 'Cotton tote bag', 'Reinforced handles and plain cotton fabric.'),
    ('batch', 'maker-x', 'Project', 'Market tote batch', 'A repeat run of cotton bags for a weekend market.'),
    ('sample-y', 'maker-y', 'Product', 'Plain cotton shopping bags', 'Clean stitched cotton shopping bags ready for medium batch runs.')
ON CONFLICT (id) DO UPDATE SET
    maker_id = EXCLUDED.maker_id,
    kind = EXCLUDED.kind,
    title = EXCLUDED.title,
    description = EXCLUDED.description;

COMMIT;
