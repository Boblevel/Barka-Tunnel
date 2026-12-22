"""Achats de sous-panels : droits délivrés atomiquement après confirmation SasPay."""
from __future__ import annotations
import calendar
import hashlib
import secrets
import uuid
from datetime import datetime, timezone
from typing import Literal
from fastapi import APIRouter, HTTPException, Response
from pydantic import Field
from .models import DeviceRequest
from .db import connect, transaction
from . import services, saspay, resellers
from . import payment_gateway as gateway, reseller_quotas
from .reseller_audit import record_event
from .reseller_access import settle_reseller_pauses
from .pricing import get_catalog, check_expected_amount, require_payments_enabled

router = APIRouter(prefix='/v1/reseller-purchases')

class OwnerRequest(DeviceRequest):
    owner_key: str = Field(min_length=40, max_length=128, pattern=r'^[a-zA-Z0-9_-]+$')

class StartRequest(OwnerRequest):
    expected_amount: int | None = Field(default=None, strict=True, ge=1, le=10_000_000)
    months: Literal[1, 2]
    quota_limit: Literal[30, 70] | None = None
    request_id: str = Field(min_length=32, max_length=64, pattern=r'^[a-zA-Z0-9-]+$')

class StatusRequest(OwnerRequest):
    payment_reference: str = Field(min_length=8, max_length=100)
    expire_pending: bool = False

class RestoreRequest(OwnerRequest):
    username: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=8, max_length=200)

def key_hash(key):
    return hashlib.sha256(key.encode()).hexdigest()

def add_months(timestamp, months):
    start = datetime.fromtimestamp(timestamp, timezone.utc)
    index = start.year * 12 + start.month - 1 + months
    year, month = index // 12, index % 12 + 1
    return int(start.replace(year=year, month=month, day=min(start.day, calendar.monthrange(year, month)[1])).timestamp())

def readable_username(cx):
    first = ('Amadou', 'Aminata', 'Adama', 'Fatou', 'Issa', 'Awa', 'Mariam', 'Moussa',
             'Oumar', 'Salimata', 'Idrissa', 'Seydou', 'Aicha', 'Karim', 'Nadia', 'Ali')
    last = ('Traore', 'Diallo', 'Ouedraogo', 'Sow', 'Barry', 'Sanogo', 'Coulibaly', 'Bamba',
            'Toure', 'Kone', 'Sangare', 'Sissoko', 'Cisse', 'Ba', 'Zongo', 'Sawadogo')
    for attempt in range(100):
        name = secrets.choice(first) + '-' + secrets.choice(last)
        if attempt >= 10:
            name += '-' + str(secrets.randbelow(900000) + 100000)
        if not cx.execute('SELECT 1 FROM reseller_accounts WHERE lower(username)=?', (name.lower(),)).fetchone():
            return name
    raise ValueError('Impossible de réserver un nom de panel, réessayez.')

def fulfill(cx, payment):
    """Called inside the payment transaction; duplicate callbacks never add time twice."""
    order = cx.execute('SELECT * FROM reseller_purchases WHERE reference=?', (payment['reference'],)).fetchone()
    if not order:
        raise ValueError('Commande revendeur introuvable')
    if order['fulfilled_at'] is not None:
        return
    now = services.now_ts()
    period_start = now
    target = order['reseller_id']
    if target is None:
        bound = cx.execute('SELECT reseller_id FROM reseller_purchase_owners WHERE owner_hash=?', (order['owner_hash'],)).fetchone()
        target = bound['reseller_id'] if bound else None
    if target is not None:
        account = cx.execute('SELECT * FROM reseller_accounts WHERE id=?', (target,)).fetchone()
        if not account or account['deleted_at'] is not None:
            # Preserve the paid receipt for support; never recreate an admin-deleted panel.
            cx.execute("UPDATE reseller_purchases SET fulfillment_error='Sous-panel supprimé. Contactez le support avec la référence du paiement.' WHERE reference=?", (payment['reference'],))
            return
        reseller_quotas.current_period(cx, account, now)
        period_start = max(now, int(account['expires_at']))
        settle_reseller_pauses(cx, target, now)
        expiry = add_months(max(now, account['expires_at']), order['months'])
        cx.execute('UPDATE reseller_accounts SET expires_at=?, updated_at=? WHERE id=?', (expiry, now, target))
        resellers._revoke_sessions(cx, target, now)
        record_event(cx, target, 'renewed', detail=services.iso(expiry))
    else:
        nonce = "v2:" + secrets.token_hex(32)
        password = resellers._recoverable_password(nonce)
        salt = secrets.token_bytes(16)
        username = readable_username(cx)
        target = cx.execute('''INSERT INTO reseller_accounts(username,password_hash,password_salt,status,expires_at,created_at,updated_at,password_nonce)
                              VALUES(?,?,?,'active',?,?,?,?)''',
                            (username, resellers._encode(resellers._password_digest(password,salt)), resellers._encode(salt), add_months(now,order['months']), now,now,nonce)).lastrowid
        record_event(cx,target,'created',detail='Achat dans l’application')
    reseller_quotas.renewed(cx, target, now, int(order['quota_limit']) if order['quota_limit'] is not None else None)
    cx.execute('INSERT OR IGNORE INTO reseller_purchase_owners(owner_hash,reseller_id) VALUES(?,?)',(order['owner_hash'],target))
    cx.execute('UPDATE reseller_purchases SET reseller_id=?,fulfilled_at=?,fulfillment_error=NULL WHERE reference=?',(target,now,payment['reference']))

def account_for_owner(owner):
    cx=connect()
    try:
        row=cx.execute('SELECT reseller_id FROM reseller_purchase_owners WHERE owner_hash=?',(owner,)).fetchone()
    finally:cx.close()
    if not row:return None
    try:return resellers.reseller_credentials(row['reseller_id'])
    except ValueError:return None

@router.post('/account')
def account(body: OwnerRequest, response: Response):
    response.headers['Cache-Control']='no-store'
    return {'account':account_for_owner(key_hash(body.owner_key))}

@router.post('/restore')
def restore(body: RestoreRequest, response: Response):
    response.headers['Cache-Control']='no-store'
    with transaction() as cx:
        row=resellers.find_reseller_by_name(cx, body.username)
        valid = resellers._verify_password(body.password,row) if row else False
        if not row:
            resellers._password_digest(body.password,b'\0'*16)
        if not valid:raise HTTPException(401,'Identifiants incorrects.')
        owner=key_hash(body.owner_key)
        current=cx.execute('SELECT reseller_id FROM reseller_purchase_owners WHERE owner_hash=?',(owner,)).fetchone()
        if current and current['reseller_id']!=row['id']:raise HTTPException(409,'Cet appareil est déjà associé à un autre sous-panel.')
        pending=cx.execute("SELECT 1 FROM reseller_purchases r JOIN payments p ON p.reference=r.reference WHERE r.owner_hash=? AND p.status IN ('creating','pending')",(owner,)).fetchone()
        if pending:raise HTTPException(409,'Terminez le paiement en cours avant de récupérer un autre compte.')
        cx.execute('INSERT OR IGNORE INTO reseller_purchase_owners VALUES(?,?)',(owner,row['id']))
    return {'account':account_for_owner(owner)}

@router.post('/start-monthly')
async def start_monthly(body: StartRequest, response: Response):
    if body.quota_limit is None:
        raise HTTPException(422, 'Choisissez une offre de 30 ou 70 codes par mois.')
    return await start(body, response)

@router.post('/start')
async def start(body: StartRequest, response: Response):
    response.headers['Cache-Control']='no-store'
    gateway.require_enabled()
    services.ensure_device(body.device_id)
    owner=key_hash(body.owner_key)
    created=False
    with transaction() as cx:
        selected = gateway.require_enabled(cx)
        existing=cx.execute('''SELECT p.* FROM reseller_purchases r JOIN payments p ON p.reference=r.reference
                               WHERE r.owner_hash=? AND r.request_id=?''',(owner,body.request_id)).fetchone()
        if existing:
            reference=existing['reference']
        else:
            require_payments_enabled("reseller", cx)
            pending=cx.execute("SELECT 1 FROM reseller_purchases r JOIN payments p ON p.reference=r.reference WHERE r.owner_hash=? AND p.status IN ('creating','pending')",(owner,)).fetchone()
            if pending:raise HTTPException(409,'Un paiement est déjà en cours. Vérifiez sa confirmation.')
            bound=cx.execute('SELECT a.* FROM reseller_purchase_owners o JOIN reseller_accounts a ON a.id=o.reseller_id WHERE o.owner_hash=?',(owner,)).fetchone()
            if bound and bound['deleted_at'] is not None:
                # Only an explicit new purchase may detach a deleted account. Old receipts remain bound.
                cx.execute('DELETE FROM reseller_purchase_owners WHERE owner_hash=?', (owner,))
                bound = None
            if bound and bound['status']!='active':
                raise HTTPException(403,'Sous-panel désactivé par l’administration. Contactez le support.')
            offer = (1 if body.quota_limit == 30 else 2) if body.quota_limit is not None else body.months
            duration_months = 1 if body.quota_limit is not None else body.months
            amount = get_catalog(cx)['prices']['reseller_'+str(offer)+'m']
            check_expected_amount(amount, body.expected_amount)
            now=services.now_ts();reference='BTR-'+uuid.uuid4().hex
            cx.execute("INSERT INTO payments(reference,device_id,plan_id,amount,currency,status,created_at,updated_at) VALUES(?,?,?,?,'XOF','creating',?,?)",(reference,body.device_id,'reseller_'+str(offer)+'m',amount,now,now))
            cx.execute('INSERT INTO reseller_purchases(reference,owner_hash,request_id,months,reseller_id,quota_limit) VALUES(?,?,?,?,?,?)',(reference,owner,body.request_id,duration_months,bound['id'] if bound else None,body.quota_limit))
            gateway.reserve(cx, reference, selected)
            created=True
    if created:
        try:
            creator = gateway.create_payment if selected == 'alphapay' else saspay.create_payment
            provider=await creator(amount=amount,currency='XOF',description=f'Barka Tunnel — Sous-panel {duration_months} mois',external_reference=reference)
            from urllib.parse import urlsplit
            url=str(provider['checkout_url']); parsed=urlsplit(url)
            if parsed.scheme!='https' or not parsed.hostname:raise saspay.SasPayError('Lien de paiement invalide')
            services.update_payment_created(reference,str(provider['id']),url)
        except saspay.SasPayError:
            # No checkout link has been delivered. Keep the receipt, report failure,
            # and require a new explicit user action instead of retrying a purchase.
            services.mark_payment_error(reference, 'Création du paiement non confirmée.')
            return {'payment_reference':reference,'status':'error','checkout_url':None,
                    'message':'Le paiement n’a pas pu être préparé. Connectez-vous à un réseau, puis réessayez.'}
    return payment_result(reference,owner)

def payment_result(reference,owner):
    cx=connect()
    try:
        row=cx.execute('''SELECT p.*, r.reseller_id,r.fulfilled_at,r.fulfillment_error FROM payments p JOIN reseller_purchases r ON r.reference=p.reference
                           WHERE p.reference=? AND r.owner_hash=?''',(reference,owner)).fetchone()
        deleted = bool(row and row['reseller_id'] is not None and cx.execute('SELECT 1 FROM reseller_accounts WHERE id=? AND deleted_at IS NOT NULL',(row['reseller_id'],)).fetchone())
    finally:cx.close()
    if not row:raise HTTPException(404,'Paiement introuvable.')
    credentials=None
    if row['status']=='paid' and row['fulfilled_at'] is not None:
        try:credentials=resellers.reseller_credentials(row['reseller_id'])
        except ValueError:pass
    return {'payment_reference':reference,'status':row['status'],'checkout_url':row['checkout_url'],'amount':row['amount'],'currency':'XOF',
            'account':credentials,'account_deleted':deleted,'fulfilled':row['fulfilled_at'] is not None,'message':row['fulfillment_error'] or {
                'paid':'Paiement confirmé.', 'pending':'Paiement en attente de confirmation.',
                'creating':'Préparation du paiement en cours.', 'failed':'Paiement annulé ou expiré.',
                'error':'Le paiement n’a pas pu être préparé. Connectez-vous à un réseau, puis réessayez.'
            }.get(row['status'],'Vérifiez votre paiement.')}

@router.post('/status')
async def status(body: StatusRequest,response: Response):
    response.headers['Cache-Control']='no-store'
    owner=key_hash(body.owner_key)
    result=payment_result(body.payment_reference,owner)
    if result['status']=='pending':
        cx=connect()
        try:row=cx.execute('SELECT * FROM payments WHERE reference=?',(body.payment_reference,)).fetchone()
        finally:cx.close()
        try:
            remote=await gateway.get_payment(row) if gateway.is_alpha(row) else await saspay.get_payment(row['provider_payment_id'])
            state=str(remote.get('status','')).upper()
            if body.expire_pending:
                state = await services.expire_idle_checkout(row, state)
            if state=='PAID':services.mark_payment_paid(body.payment_reference)
            elif state in {'CANCELLED','EXPIRED'}:services.mark_payment_failed(body.payment_reference)
        except saspay.SasPayError:pass
    return payment_result(body.payment_reference,owner)


@router.post('/cancel')
async def cancel(body: StatusRequest, response: Response):
    """On checkout return, cancel only after provider confirmation, never by UI guess."""
    from .reseller_checkout import cancel_checkout
    response.headers['Cache-Control'] = 'no-store'
    owner = key_hash(body.owner_key)
    result = payment_result(body.payment_reference, owner)
    if result['status'] != 'pending':
        return result
    cx = connect()
    try:
        row = cx.execute('SELECT * FROM payments WHERE reference=?',
                         (body.payment_reference,)).fetchone()
    finally:
        cx.close()
    try:
        remote = await gateway.get_payment(row) if gateway.is_alpha(row) else await saspay.get_payment(row['provider_payment_id'])
        state = str(remote.get('status', '')).upper()
        if state == 'PENDING':
            remote = await gateway.cancel_payment(row) if gateway.is_alpha(row) else await cancel_checkout(row['provider_payment_id'])
            state = str(remote.get('status', '')).upper()
        if state == 'PAID':
            services.mark_payment_paid(body.payment_reference)
        elif state in {'CANCELLED', 'EXPIRED'}:
            # The conditional update cannot overwrite a simultaneous paid webhook.
            services.mark_payment_failed(body.payment_reference)
        else:
            raise saspay.SasPayError('Statut non confirmé')
    except saspay.SasPayError:
        result = payment_result(body.payment_reference, owner)
        if result['status'] == 'paid':
            return result
        raise HTTPException(503, 'Connectez-vous à un réseau, puis réessayez.')
    return payment_result(body.payment_reference, owner)
