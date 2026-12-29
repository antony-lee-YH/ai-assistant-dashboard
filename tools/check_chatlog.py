from azure.cosmos import CosmosClient

URL = "https://aocc-cosmosdb.documents.azure.com:443"
KEY = "w8La4vFtkLYrDhCRoLsnsN64fPEnlQSqwby9UPj8fgPQnDadnym7T8YDGhDNJai4wKaOmh5cR2d1ACDb5ASlwA=="

client = CosmosClient(URL, credential=KEY, consistency_level="Session")
container = (client.get_database_client("aocc-ai-assistant")
                   .get_container_client("chatLog"))

query = """
SELECT TOP 1 * FROM c WHERE c._ts < 1797100000 ORDER BY c._ts DESC
"""
for item in container.query_items(query, enable_cross_partition_query=True):
    print(item)