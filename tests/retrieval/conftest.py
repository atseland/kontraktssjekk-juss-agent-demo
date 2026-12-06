def pytest_configure(config):
    config.addinivalue_line("markers", "integrasjon: krever Postgres, OpenSearch og Neo4j (hoppes over uten)")
