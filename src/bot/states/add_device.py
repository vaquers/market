from aiogram.fsm.state import State, StatesGroup


class AddDeviceFSM(StatesGroup):
    brand = State()
    lineup = State()
    model = State()
    storage = State()
    color = State()
    condition = State()
    battery = State()
    price = State()
    sim_type = State()
    defects = State()
    media = State()
    preview = State()
