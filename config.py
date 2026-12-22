from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    prowlarr_url: str = "http://192.168.1.203:9696"
    prowlarr_api_key: str
    qbit_url: str = "http://192.168.1.202:8080"
    qbit_username: str
    qbit_password: str
    library_url: str = ""

    # Onglet « Coups de cœur » : masqué sans clé C411, non personnalisé sans BookOrbit.
    c411_api_key: str = ""
    bookorbit_url: str = ""
    bookorbit_user: str = ""
    bookorbit_password: str = ""
    data_dir: str = "data"

    model_config = {"env_file": ".env"}


settings = Settings()
