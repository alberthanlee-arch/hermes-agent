from pathlib import Path

cust_path = Path('/Users/lee/.hermes/hermes-agent/tmp_customer_list_assembler.py')
text = cust_path.read_text()
if 'def build_cached_customer_summary' not in text:
    text += '''\n\ndef build_cached_customer_summary(row: dict[str, Any]) -> dict[str, Any]:\n    return {\n        \"id\": row.get(\"id\"),\n        \"n\": row.get(\"n\", \"\"),\n        \"cn\": row.get(\"cn\", \"\"),\n        \"ph\": row.get(\"ph\", \"\"),\n        \"ph2\": row.get(\"ph2\", \"\"),\n        \"em\": row.get(\"em\", \"\"),\n        \"ad\": row.get(\"ad\", \"\"),\n        \"city\": row.get(\"city\", \"\"),\n        \"state\": row.get(\"state\", \"\"),\n        \"url\": row.get(\"url\", \"\"),\n    }\n\n\ndef build_customer_search_row(row: dict[str, Any], *, duplicate_count: int = 0) -> dict[str, Any]:\n    return {\n        \"id\": row.get(\"id\"),\n        \"company_name\": row.get(\"n\", \"\"),\n        \"contact_name\": row.get(\"cn\", \"\"),\n        \"phone\": row.get(\"ph\", \"\"),\n        \"email\": row.get(\"em\", \"\"),\n        \"address\": row.get(\"ad\", \"\"),\n        \"city\": row.get(\"city\", \"\"),\n        \"state\": row.get(\"state\", \"\"),\n        \"gsa_url\": row.get(\"url\", \"\"),\n        \"is_duplicate_contact\": duplicate_count >= 2,\n        \"duplicate_count\": duplicate_count if duplicate_count >= 2 else 0,\n    }\n'''
    cust_path.write_text(text)
print('patched customer_list temp')
