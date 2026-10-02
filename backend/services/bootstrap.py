async def build_app(config: Config) -> Container:
    db_manager = await create_db_manager(config.db_url)

    remna_manager = RemnaVPNManager(
        remnawave_url=config.remnawave_url,
        remna_token=config.remna_token,
        bot_url=config.bot_url,
        db_manager=db_manager,
    )

    return Container(db_manager=db_manager, remna_manager=remna_manager)