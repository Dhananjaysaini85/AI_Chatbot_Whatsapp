from copy import deepcopy

class Step:
    START = "START"
    AWAITING_OTP = "AWAITING_OTP"
    AWAITING_NAME = "AWAITING_NAME"
    AWAITING_EMAIL = "AWAITING_EMAIL"
    HOME = "HOME"
    AWAITING_LOCATION = "AWAITING_LOCATION"
    STATION_LIST = "STATION_LIST"
    CONNECTOR_LIST = "CONNECTOR_LIST"
    AWAITING_CHARGE_AMT = "AWAITING_CHARGE_AMT"
    AWAITING_KWH_INPUT = "AWAITING_KWH_INPUT"
    AWAITING_CUSTOM_CHARGE_AMT = "AWAITING_CUSTOM_CHARGE_AMT"
    CHARGING = "CHARGING"
    AWAITING_STOP_CONFIRM = "AWAITING_STOP_CONFIRM"
    AWAITING_PAYMENT = "AWAITING_PAYMENT"
    AWAITING_CUSTOM_PAY_AMT = "AWAITING_CUSTOM_PAY_AMT"


DB = {}


async def get_state(phone):
    return deepcopy(DB.get(phone, {"step": Step.START}))


async def set_state(phone, state):
    DB[phone] = deepcopy(state)


async def clear_state(phone):
    DB.pop(phone, None)


async def update_state(phone, _existing=None, **kwargs):

    if _existing:
        state = dict(_existing)
    else:
        state = await get_state(phone)

    state.update(kwargs)

    await set_state(phone, state)

    return state