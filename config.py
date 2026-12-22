from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    prowlarr_url: str = "http://192.168.1.25:9696"
    prowlarr_api_key: str
    qbit_url: str = "http://192.168.1.20:8080"
    qbit_username: str
    qbit_password: str
    library_url: str = ""

    # Onglet « Coups de cœur » : masqué sans clé C411, non personnalisé sans BookOrbit.
    c411_api_key: str = ""
    bookorbit_url: str = ""
    bookorbit_user: str = ""
    bookorbit_password: str = ""
    # Adresse de BookOrbit vue par les lecteurs, pour ouvrir un livre depuis Huguette.
    bookorbit_public_url: str = ""
    data_dir: str = "data"

    model_config = {"env_file": ".env"}


settings = Settings()
