import datetime
import decimal
import os
import tempfile
from unittest.mock import Mock, patch

import pandas as pd
import pytest

from informa.plugins.tob import (
    NoExtractionError,
    Order,
    OrderLine,
    State,
    Wine,
    cli,
    extract_wines,
    main,
    merge_upstream,
    parse_email,
)


def invoke(cmd, *args):
    'Call the underlying callback, which Informa.configure_cli moves to inner_callback'
    callback = getattr(cmd, 'inner_callback', cmd.callback)
    return callback(*args)


@pytest.fixture
def temp_state_dir():
    with tempfile.TemporaryDirectory() as tmpdir:
        with patch.dict(os.environ, {'STATE_DIR': tmpdir}):
            yield tmpdir


class TestMainGmailUnreachable:
    '''main returns 0 when Gmail is unreachable, not a phantom count of 1

    Fails without the nothing-to-do contract: a None return becomes 1 via the count fallback.
    '''

    def test_returns_zero_when_gmail_unreachable(self, temp_state_dir):
        with patch.dict(os.environ, {'GSUITE_OAUTH_CREDS': '/tmp/fake-creds.json'}):
            with patch('informa.plugins.tob.gspread.service_account', return_value=Mock()):
                with patch('informa.plugins.tob.get_as_dataframe', return_value=pd.DataFrame()):
                    with patch('informa.plugins.tob.check_for_email', return_value=None):
                        assert main(State()) == 0


class TestParseEmailMissingBody:
    '''parse_email returns None when the email body is missing

    Fails without the guard: selecting on the None body raises AttributeError.
    '''

    def test_missing_body_returns_none(self):
        assert parse_email('<html><head></head></html>') is None


class TestParseEmailNoExtraction:
    '''parse_email returns None when an item extraction fails

    Fails without the guard: NoExtractionError escapes the item loop.
    '''

    def test_no_extraction_error_returns_none(self, http_response):
        html = http_response('tob_email_18260')

        with patch('informa.plugins.tob.extract_wines', side_effect=NoExtractionError('nope')):
            assert parse_email(html) is None


class TestMainAlarmOnce:
    '''main alarms once per message id for failed extractions, via failed_extractions state

    Fails without the alarm-once contract: no alarm fires at all, or it repeats every run.
    '''

    def _main_with_failed_extraction(self, state):
        msg = Mock(id='msg-1', date='2026-01-01')

        with patch.dict(os.environ, {'GSUITE_OAUTH_CREDS': '/tmp/fake-creds.json'}):
            with patch('informa.plugins.tob.gspread.service_account', return_value=Mock()):
                with patch('informa.plugins.tob.get_as_dataframe', return_value=pd.DataFrame()):
                    with patch('informa.plugins.tob.check_for_email', return_value=[msg]):
                        with patch('informa.plugins.tob.parse_email', return_value=None):
                            with patch('informa.plugins.tob.raise_alarm') as mock_alarm:
                                main(state)

        return mock_alarm

    def test_alarms_once_per_message(self, temp_state_dir):
        '''The alarm fires once for a new failed message, and never again for the same id

        Fails without the once-per-message alarm: the first alarm mock was previously discarded
        and only the parse_email→None path was exercised, so a missing first alarm or a missing
        raised-NoExtractionError handler went unnoticed.
        '''
        state = State()
        msg = Mock(id='msg-1', date='2026-01-01')

        with patch.dict(os.environ, {'GSUITE_OAUTH_CREDS': '/tmp/fake-creds.json'}):
            with patch('informa.plugins.tob.gspread.service_account', return_value=Mock()):
                with patch('informa.plugins.tob.get_as_dataframe', return_value=pd.DataFrame()):
                    with patch('informa.plugins.tob.check_for_email', return_value=[msg]):
                        with patch('informa.plugins.tob.parse_email', return_value=None):
                            with patch('informa.plugins.tob.raise_alarm') as mock_alarm:
                                main(state)
                                main(state)

        assert mock_alarm.call_count == 1, f'expected one alarm across two runs, got {mock_alarm.call_count}'
        assert state.failed_extractions == ['msg-1']

    def test_alarms_once_on_raised_no_extraction_error(self, temp_state_dir):
        '''The raised-NoExtractionError path also alarms exactly once per message

        Fails without main's NoExtractionError handler: removing it left all tests green.
        '''
        state = State()
        msg = Mock(id='msg-raised', date='2026-01-02')

        with patch.dict(os.environ, {'GSUITE_OAUTH_CREDS': '/tmp/fake-creds.json'}):
            with patch('informa.plugins.tob.gspread.service_account', return_value=Mock()):
                with patch('informa.plugins.tob.get_as_dataframe', return_value=pd.DataFrame()):
                    with patch('informa.plugins.tob.check_for_email', return_value=[msg]):
                        with patch('informa.plugins.tob.parse_email', side_effect=NoExtractionError('nope')):
                            with patch('informa.plugins.tob.raise_alarm') as mock_alarm:
                                main(state)
                                main(state)

        assert mock_alarm.call_count == 1
        assert state.failed_extractions == ['msg-raised']


class TestHistoryEmpty:
    '''plugin tob history prints a message instead of raising on empty state

    Fails without the guard: sorting an empty frame raises KeyError 'number'.
    '''

    def test_prints_message_on_empty_state(self, temp_state_dir, capsys):
        from informa.lib.plugin import InformaPlugin

        plugin = InformaPlugin(__import__('informa.plugins.tob', fromlist=['tob']))
        state_cmd = cli.commands['history']
        invoke(state_cmd, plugin)

        assert 'No orders' in capsys.readouterr().out


@patch('requests.get')
def test_tob_extract_single_wine_23025(mock_requests_get, http_response):
    '''
    Test parsing single wine as found in 23025 (2024-09-20)
    https://theotherbordeaux.com/shop/red-wine/elegant-bordeaux-2/
    '''
    mock_requests_get.return_value = Mock(text=http_response('tob_site_single_23025'))

    wines = extract_wines('fakeurl')
    assert wines[0] == Wine(
        title='“Pezat” Bordeaux Supérieur 2022',
        tag='Elegant Bordeaux',
        url='fakeurl',
        price=decimal.Decimal('34.95'),
        image_url='https://theotherbordeaux.com/wp-content/uploads/pezat.jpg',
    )


@patch('requests.get')
def test_tob_extract_single_wine_24561(mock_requests_get, http_response):
    '''
    Test parsing single wine as found in 24561 (2024-11-17)
    https://theotherbordeaux.com/shop/pre-departure-offers/rich-red-cotes-du-rhone-fclmarch25/
    '''
    mock_requests_get.return_value = Mock(text=http_response('tob_site_single_24561'))

    wines = extract_wines('fakeurl')
    assert wines[0] == Wine(
        title='Juliette Avril Côtes du Rhône 2022',
        tag='#2. Domaine Juliette Avril Côtes-du-Rhône rouge 2022.',
        url='fakeurl',
        price=decimal.Decimal('26.95'),
        paid=decimal.Decimal('19.95'),
        image_url='https://theotherbordeaux.com/wp-content/uploads/ja-cdr-new.jpg',
    )


@patch('requests.get')
def test_tob_extract_single_wine_26876(mock_requests_get, http_response):
    '''
    Test parsing single wine as found in 26876 (2025-02-24)
    https://theotherbordeaux.com/shop/pre-departure-offers/domaine-croze-granier-lirac-sisyphe-2023/
    '''
    mock_requests_get.return_value = Mock(text=http_response('tob_site_single_26876'))

    wines = extract_wines('fakeurl')
    assert wines[0] == Wine(
        title='Domaine Croze-Granier Lirac “Sisyphe” 2023',
        tag='Due to low stock, this wine can only now be ordered in the Early-Winter Mixed 6-pack (click here to order it), where there is one bottle of it in each Mixed 6-pack. I apologise for any disappointment this may cause and I will be looking to get in another – bigger – shipment of this wine later in the year. I had underestimated how popular it would be.',
        url='fakeurl',
        price=decimal.Decimal('47.95'),
        paid=decimal.Decimal('34.95'),
        image_url='https://theotherbordeaux.com/wp-content/uploads/cg-lirac.jpg',
    )


@patch('requests.get')
def test_tob_extract_single_wine_powerhouse(mock_requests_get, http_response):
    '''
    Test parsing the ChatGPT-generated single wine page for Powerhouse Bordeaux (2026-06-04)
    https://theotherbordeaux.com/shop/pre-departure-offers/powerhouse-bordeaux/
    '''
    mock_requests_get.return_value = Mock(text=http_response('tob_site_single_powerhouse'))

    wines = extract_wines('fakeurl')
    assert wines[0] == Wine(
        title='“Enclos de Virginie” Bordeaux 2022, by JL Thunevin.',
        tag='Powerhouse Bordeaux',
        url='fakeurl',
        price=decimal.Decimal('45.95'),
        paid=decimal.Decimal('33.95'),
        image_url='https://theotherbordeaux.com/wp-content/uploads/enclos-virg-up.jpg',
    )


@patch('requests.get')
def test_tob_extract_single_wine_meaty(mock_requests_get, http_response):
    '''
    Test parsing a current single wine page with an h2 description title.
    '''
    mock_requests_get.return_value = Mock(text=http_response('tob_site_single_meaty'))

    wines = extract_wines('fakeurl')

    assert wines[0].title == 'Château Rouzerol, Castillon Côtes-de-Bordeaux 2022.'


@patch('requests.get')
def test_tob_extract_single_wine_sale_price(mock_requests_get):
    mock_requests_get.return_value = Mock(
        text='''
        <html><body>
        <h1>Peachy Chardonnay</h1>
        <div class="summary"><p class="price">$ 47.95 Original price was: $47.95. $ 26.37 Current price is: $26.37.</p></div>
        <div id="tab-description"><h2>Peachy Chardonnay 2024</h2></div>
        </body></html>
        '''
    )

    wines = extract_wines('fakeurl')

    assert wines[0].price == decimal.Decimal('26.37')


@patch('requests.get')
def test_tob_extract_wines_25751(mock_requests_get, http_response):
    '''
    Test parsing a ready-to-ship mixed 6 pack in 25751 (2024-12-31)
    https://theotherbordeaux.com/shop/mixed-selections/summer-essentials-6-pack-30-off/
    '''
    mock_requests_get.side_effect = [
        Mock(text=http_response('tob_site_pack_25751')),
        Mock(text=http_response('tob_site_pack_25751_item_1')),
        Mock(text=http_response('tob_site_pack_25751_item_2')),
        Mock(text=http_response('tob_site_pack_25751_item_3')),
        Mock(text=http_response('tob_site_pack_25751_item_4')),
        Mock(text=http_response('tob_site_pack_25751_item_5')),
        Mock(text=http_response('tob_site_pack_25751_item_6')),
    ]

    wines = extract_wines('fakeurl', OrderLine(decimal.Decimal('236.34'), 6))
    assert wines == [
        Wine(tag='Premier Cru Complexity', url='https://theotherbordeaux.com/shop/white-wine/champagne-veuve-maitre-geoffroy-pulsation-premier-cru-brut-nv/',
             price=decimal.Decimal('94.95'), paid=decimal.Decimal('66.45'),
             image_url='https://theotherbordeaux.com/wp-content/uploads/vmg1er-high-definition-.jpg', title='Champagne Veuve Maître Geoffroy “Pulsation” Premier Cru Brut NV.'),
        Wine(tag='Yours Sancerre-ly!', url='https://theotherbordeaux.com/shop/white-wine/novdec24domaine-des-cotes-blanches-sancerre-blanc-2023/',
             price=decimal.Decimal('67.95'), paid=decimal.Decimal('47.55'),
             image_url='https://theotherbordeaux.com/wp-content/uploads/millet-sancerre.png', title='Domaine des Côtes Blanches Sancerre Blanc 2023. NEW vintage.'),
        Wine(tag='Saint-Émilion Grand Cru', url='https://theotherbordeaux.com/shop/red-wine/la-reserve-de-chateau-palais-cardinal-saint-emilion-grand-cru-2022/',
             price=decimal.Decimal('53.95'), paid=decimal.Decimal('37.76'),
             image_url='https://theotherbordeaux.com/wp-content/uploads/palais-cardinal-reserve-up-1.jpg', title='La Réserve de Château Palais Cardinal, Saint-Émilion Grand Cru 2022. New vintage.'),
        Wine(tag='Burgundy Brut', url='https://theotherbordeaux.com/shop/white-wine/moingeon-2022-sparkling-brut-from-burgundy/',
             price=decimal.Decimal('48.95'), paid=decimal.Decimal('34.26'),
             image_url='https://theotherbordeaux.com/wp-content/uploads/bbb-moingeon-up.png', title='Moingeon 2022 Sparkling Brut from Burgundy. New vintage.'),
        Wine(tag='V-V-V Vouvray', url='https://theotherbordeaux.com/shop/white-wine/vieux-vauvert-vouvray-2023/',
             price=decimal.Decimal('37.95'), paid=decimal.Decimal('26.56'),
             image_url='https://theotherbordeaux.com/wp-content/uploads/vieux-vauvert-up.jpg', title='Vieux Vauvert Vouvray 2023. New vintage.'),
        Wine(tag='Bordeaux Supérieur for Summer', url='https://theotherbordeaux.com/shop/red-wine/chateau-haut-boutisse-bordeaux-superieur-2023/',
             price=decimal.Decimal('33.95'), paid=decimal.Decimal('23.76'),
             image_url='https://theotherbordeaux.com/wp-content/uploads/haut-boutisse-up.png', title='Château Haut-Boutisse Bordeaux Supérieur 2023. New vintage.'),
    ]


@patch('requests.get')
def test_tob_extract_wines_18523(mock_requests_get, http_response):
    '''
    Test parsing a ready-to-ship mixed 6 pack in order 18523 (2024-03-28)
    https://theotherbordeaux.com/shop/red-wine/all-reds-mixed-6-pack-special-20-off/
    '''
    mock_requests_get.side_effect = [
        Mock(text=http_response('tob_site_pack_18523')),
        Mock(text=http_response('tob_site_pack_18523_item_1')),
        Mock(text=http_response('tob_site_pack_18523_item_2')),
        Mock(text=http_response('tob_site_pack_18523_item_3')),
        Mock(text=http_response('tob_site_pack_18523_item_4')),
        Mock(text=http_response('tob_site_pack_18523_item_5')),
        Mock(text=http_response('tob_site_pack_18523_item_6')),
    ]

    wines = extract_wines('fakeurl', OrderLine(decimal.Decimal('415.44'), 12))
    assert wines == [
        Wine(tag='Château Lapelletrie Saint-Émilion Grand Cru', url='https://theotherbordeaux.com/shop/red-wine/saint-emilion-grand-cru-chateau-lapelletrie-2019-janfeb24/',
             price=decimal.Decimal('68.95'), paid=decimal.Decimal('55.15'),
             image_url='https://theotherbordeaux.com/wp-content/uploads/Lapelletrie-up.jpg', title='Château Lapelletrie Saint-Émilion Grand Cru 2019. NEW VINTAGE'),
        Wine(tag='Crozes-Hermitage Shiraz “Origine” by Dom. Remizières', url='https://theotherbordeaux.com/shop/red-wine/marchapril24domaine-des-remizieres-origine-crozes-hermitage-red-2022-copy/',
             price=decimal.Decimal('51.95'), paid=decimal.Decimal('41.55'),
             image_url='https://theotherbordeaux.com/wp-content/uploads/remiz-origine-up.png', title='#8. Domaine des Remizières “Origine” Crozes-Hermitage RED 2022. NEW VINTAGE.'),
        Wine(tag='“L’Enclos de Virginie” Bordeaux', url='https://theotherbordeaux.com/shop/in-transit/lenclos-de-virginie-bordeaux-red-2020-by-jl-thunevin/',
             price=decimal.Decimal('37.95'), paid=decimal.Decimal('30.35'),
             image_url='https://theotherbordeaux.com/wp-content/uploads/enclos-virg-up.jpg', title='“L’Enclos de Virginie” Bordeaux red 2020 by JL Thunevin. NEW VINTAGE'),
        Wine(tag='Muscular Maucoil Côtes-du-Rhône Villages', url='https://theotherbordeaux.com/shop/red-wine/chateau-de-maucoil-cotes-du-rhone-villages-red-2022janfeb2024/',
             price=decimal.Decimal('37.95'), paid=decimal.Decimal('30.35'),
             image_url='https://theotherbordeaux.com/wp-content/uploads/Rhône-maucoil-cdrv-up.jpg', title='Château Maucoil Côtes-du-Rhône Villages RED 2022. NEW VINTAGE.'),
        Wine(tag='Vignobles des Quatre Vents “Z” Bordeaux 2020', url='https://theotherbordeaux.com/shop/red-wine/marchapril24rich-bordeaux-z-2020-copy/',
             price=decimal.Decimal('32.95'), paid=decimal.Decimal('26.35'),
             image_url='https://theotherbordeaux.com/wp-content/uploads/Z19-up.png', title='Vignobles des Quatre Vents “Z” Bordeaux 2020.'),
        Wine(tag='Château Haut Boutisse red 2022 from Bordeaux', url='https://theotherbordeaux.com/shop/red-wine/marchapril24chateau-haut-boutisse-red-2022-from-bordeaux-copy/',
             price=decimal.Decimal('29.95'), paid=decimal.Decimal('23.96'),
             image_url='https://theotherbordeaux.com/wp-content/uploads/haut-boutisse-up.png', title='Château Haut-Boutisse RED 2022, Bordeaux. NEW VINTAGE.'),
    ]


@patch('requests.get')
def test_tob_extract_wines_21867(mock_requests_get, http_response):
    '''
    Test parsing a ready-to-ship mixed 6 pack in 21867 (2024-08-02)
    https://theotherbordeaux.com/shop/uncategorised/your-late-spring-mixed-six-burgundy-sancerre-chateauneuf-du-pape/
    '''
    mock_requests_get.side_effect = [
        Mock(text=http_response('tob_site_pack_21867')),
    ]

    wines = extract_wines('fakeurl', decimal.Decimal('278.70'))
    assert wines == [
        Wine(tag='New Vintage Côtes-du-Rhône Villages', url='fakeurl',
             price=decimal.Decimal('40.95'), paid=decimal.Decimal('29.95'),
             image_url='https://mcusercontent.com/1df7f0c4203a2fe37d91154b0/images/f250265a-83bb-5cf1-c8ba-b6d182a36754.jpg'),
        Wine(tag='Burgundy Blanc de Blancs', url='fakeurl',
             price=decimal.Decimal('53.95'), paid=decimal.Decimal('39.95'),
             image_url='https://mcusercontent.com/1df7f0c4203a2fe37d91154b0/images/01c432a9-777f-fa45-1435-988df1d1f093.jpg'),
        Wine(tag='The Dark Side of Sancerre', url='fakeurl',
             price=decimal.Decimal('67.95'), paid=decimal.Decimal('49.95'),
             image_url='https://mcusercontent.com/1df7f0c4203a2fe37d91154b0/images/0f6e2a43-528f-3047-c0bb-d31118ab4e18.png'),
        Wine(tag='New Vintage Sancerre', url='fakeurl',
             price=decimal.Decimal('67.95'), paid=decimal.Decimal('49.95'),
             image_url='https://mcusercontent.com/1df7f0c4203a2fe37d91154b0/images/28253878-4d69-d5b0-77fe-0d398d869931.png'),
        Wine(tag='Premier Cru White Burgundy', url='fakeurl',
             price=decimal.Decimal('80.95'), paid=decimal.Decimal('59.95'),
             image_url='https://mcusercontent.com/1df7f0c4203a2fe37d91154b0/images/7c6b49c6-7684-02bc-6ae5-e69e4073d04e.jpg'),
        Wine(tag='Full throttle CNDP', url='fakeurl',
             price=decimal.Decimal('107.95'), paid=decimal.Decimal('79.95'),
             image_url='https://mcusercontent.com/1df7f0c4203a2fe37d91154b0/images/553f8420-7a8a-938c-1ce7-9116ac26e93e.png'),
    ]


@patch('requests.get')
def test_tob_extract_wines_uses_user_agent(mock_requests_get, http_response):
    '''
    Test extract_wines sends a User-Agent header (the site blocks headerless requests)
    '''
    mock_requests_get.return_value = Mock(text=http_response('tob_site_single_23025'))

    extract_wines('fakeurl')

    assert mock_requests_get.call_args.kwargs.get('headers', {}).get('User-Agent')


@patch('informa.plugins.tob.extract_wines')
def test_tob_parse_email_18260(mock_extract_wines, http_response):
    '''
    Test parsing pre-departure singles email, order 18260 (2024-03-20)
    '''
    mock_extract_wines.side_effect = (
        [Wine(tag='White Burgundy: Berthenet “Tête de Cuvée” (100% Chardonnay)', price=decimal.Decimal('59.95'), title='Domaine Berthenet Montagny “Tête de Cuvée” 2022.')],
        [Wine(tag='Red Burgundy: Domaine Berthenet Pinot Noir', price=decimal.Decimal('51.95'), title='Domaine Berthenet Bourgogne Rouge Pinot Noir 2022.')],
        [Wine(tag='Shiraz blend: Château Lastours “Tradition” Gaillac red 2020', price=decimal.Decimal('28.95'), title='Château Lastours “Tradition”, red wine from Gaillac (between Bordeaux and the Med’) from vintage 2020. NEW vintage.')],
        [Wine(tag='Pure Merlot: Château Pithivier Bordeaux 2020', price=decimal.Decimal('25.95'), title='Château Pithivier Bordeaux red.')],
    )

    order = parse_email(http_response('tob_email_18260'))

    assert order.number == 18260
    assert order.date == datetime.date(2024, 3, 20)
    assert order.total == decimal.Decimal('168.70')
    assert order.discount == 0
    assert order.wines[0].paid is not None and order.wines[0].paid > 0
    assert divmod(sum([w.paid for w in order.wines]), 1)[0] == decimal.Decimal(168)


@patch('informa.plugins.tob.extract_wines')
def test_tob_parse_email_25751(mock_extract_wines, http_response):
    '''
    Test parsing pre-departure singles email, order 25751 (2024-12-31)
    '''
    mock_extract_wines.return_value = (
        [
            Wine(tag='Premier Cru Complexity', title='Champagne Veuve Maître Geoffroy “Pulsation” Premier Cru Brut NV.',
                 price=decimal.Decimal('94.95'), paid=decimal.Decimal('66.45')),
            Wine(tag='Yours Sancerre-ly!', title='Domaine des Côtes Blanches Sancerre Blanc 2023. NEW vintage.',
                 price=decimal.Decimal('67.95'), paid=decimal.Decimal('47.55')),
            Wine(tag='Saint-Émilion Grand Cru', title='La Réserve de Château Palais Cardinal, Saint-Émilion Grand Cru 2022. New vintage.',
                 price=decimal.Decimal('53.95'), paid=decimal.Decimal('37.76')),
            Wine(tag='Burgundy Brut', title='Moingeon 2022 Sparkling Brut from Burgundy. New vintage.',
                 price=decimal.Decimal('48.95'), paid=decimal.Decimal('34.26')),
            Wine(tag='V-V-V Vouvray', title='Vieux Vauvert Vouvray 2023. New vintage.',
                 price=decimal.Decimal('37.95'), paid=decimal.Decimal('26.56')),
            Wine(tag='Bordeaux Supérieur for Summer', title='Château Haut-Boutisse Bordeaux Supérieur 2023. New vintage.',
                 price=decimal.Decimal('33.95'), paid=decimal.Decimal('23.76')),
        ]
    )

    order = parse_email(http_response('tob_email_25751'))

    assert order.number == 25751
    assert order.date == datetime.date(2024, 12, 31)
    assert order.total == decimal.Decimal('236.34')
    assert order.discount == 0
    assert order.wines[0].paid is not None and order.wines[0].paid > 0
    assert divmod(sum([w.paid for w in order.wines]), 1)[0] == decimal.Decimal(236)


@patch('informa.plugins.tob.extract_wines')
def test_tob_parse_email_20405(mock_extract_wines, http_response):
    '''
    Test parsing double pack email with fixed discount, order 20405 (2024-06-09)
    '''
    mock_extract_wines.return_value = (
        [
            Wine(tag='Swaggering Côtes du Rhône', price=decimal.Decimal('32.95'), paid=decimal.Decimal('23.95')),
            Wine(tag='Rampant Roussillon red', price=decimal.Decimal('35.95'), paid=decimal.Decimal('25.95')),
            Wine(tag='Burgundian Chardonnay', price=decimal.Decimal('40.95'), paid=decimal.Decimal('29.95')),
            Wine(tag='Sancerre first, Sauvignon second', price=decimal.Decimal('64.95'), paid=decimal.Decimal('47.95')),
            Wine(tag='Artisan Châteauneuf du Pape', price=decimal.Decimal('80.95'), paid=decimal.Decimal('59.95')),
            Wine(tag='Valandraud Saint-Émilion Grand Cru', price=decimal.Decimal('94.95'), paid=decimal.Decimal('69.95')),
            Wine(tag='Swaggering Côtes du Rhône', price=decimal.Decimal('32.95'), paid=decimal.Decimal('23.95')),
            Wine(tag='Rampant Roussillon red', price=decimal.Decimal('35.95'), paid=decimal.Decimal('25.95')),
            Wine(tag='Burgundian Chardonnay', price=decimal.Decimal('40.95'), paid=decimal.Decimal('29.95')),
            Wine(tag='Sancerre first, Sauvignon second', price=decimal.Decimal('64.95'), paid=decimal.Decimal('47.95')),
            Wine(tag='Artisan Châteauneuf du Pape', price=decimal.Decimal('80.95'), paid=decimal.Decimal('59.95')),
            Wine(tag='Valandraud Saint-Émilion Grand Cru', price=decimal.Decimal('94.95'), paid=decimal.Decimal('69.95')),
        ]
    )

    order = parse_email(http_response('tob_email_20405'))

    assert order.number == 20405
    assert order.date == datetime.date(2024, 6, 9)
    assert order.total == decimal.Decimal('465.40')
    assert order.discount == decimal.Decimal(50)
    assert order.wines[0].paid is not None and order.wines[0].paid > 0
    assert divmod(sum([w.paid for w in order.wines]), 1)[0] == decimal.Decimal(465)


@patch('informa.plugins.tob.extract_wines')
def test_tob_parse_email_38073(mock_extract_wines, http_response):
    '''
    Test parsing a single pack email with order-totals table, order 38073 (2026-06-04)
    '''
    mock_extract_wines.return_value = (
        [
            Wine(
                tag='Powerhouse Bordeaux',
                price=decimal.Decimal('29.95'),
                paid=decimal.Decimal('33.95'),
                title='Powerhouse Bordeaux 2023.',
            ),
        ]
    )

    order = parse_email(http_response('tob_email_38073'))

    assert order.number == 38073
    assert order.date == datetime.date(2026, 6, 4)
    assert order.total == decimal.Decimal('179.70')
    assert order.discount == 0
    assert order.wines[0].paid is not None and order.wines[0].paid > 0
    assert order.wines[0].paid == decimal.Decimal('29.95')
    assert divmod(sum([w.paid for w in order.wines]), 1)[0] == decimal.Decimal(179)


def test_tob_merge_upstream_replaces_state_with_sheet_history():
    existing = [Order(number=1, date=datetime.date(2020, 1, 1), total=decimal.Decimal(1), discount=decimal.Decimal(0))]
    sheet = pd.DataFrame(
        [
            {
                'number': 38048,
                'date': datetime.date(2026, 6, 2),
                'total': decimal.Decimal('175.70'),
                'discount': decimal.Decimal(0),
                'wine.title': 'Château Rouzerol, Castillon Côtes-de-Bordeaux 2022.',
                'wine.url': 'https://example.test/rouzerol',
                'wine.tag': 'Meaty Bordeaux Merlot',
                'wine.price': decimal.Decimal('34.95'),
                'wine.paid': decimal.Decimal('24.95'),
                'wine.image_url': 'https://example.test/rouzerol.jpg',
                'wine.identifier': 'wine-1',
            }
        ]
    )

    merge_upstream(sheet, existing)

    assert len(existing) == 1
    assert existing[0].number == 38048
    assert existing[0].wines[0].title == 'Château Rouzerol, Castillon Côtes-de-Bordeaux 2022.'
