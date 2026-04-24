from __future__ import annotations

from typing import Any, Callable

from app.gsa import client as gsa


class CustomerNotFoundError(Exception):
    """Raised when a requested AJ App customer cannot be resolved."""


class InvalidCustomerIdError(Exception):
    """Raised when the supplied AJ App customer id is not a valid integer."""


def _format_address(addr: dict[str, Any] | None) -> dict[str, Any] | None:
    if not addr:
        return None
    return {
        "address_id": addr.get("AddressId"),
        "location_name": addr.get("LocationName") or "",
        "address1": addr.get("Address1") or "",
        "address2": addr.get("Address2") or "",
        "city": addr.get("City") or "",
        "state": addr.get("State") or "",
        "zipcode": addr.get("Zipcode") or "",
        "country": addr.get("Country") or "",
        "contact_name": addr.get("ContactName") or "",
        "contact_phone": addr.get("ContactPhone") or "",
        "is_billing": bool(addr.get("IsBilling")),
    }


def _format_contact(contact: dict[str, Any] | None) -> dict[str, Any] | None:
    if not contact:
        return None
    return {
        "contact_id": contact.get("ContactId"),
        "title": contact.get("Title") or "",
        "name": contact.get("Name") or "",
        "email": contact.get("Email") or "",
        "phone": contact.get("Phone") or "",
        "fax": contact.get("Fax") or "",
    }


def build_customer_detail_contract(
    data: dict[str, Any],
    *,
    customer_id: int,
    tier_name_resolver: Callable[[Any], str | None] | None = None,
) -> dict[str, Any]:
    raw_addresses = data.get("Addresses") or []
    billing_address = None
    shipping_addresses = []
    for raw_addr in raw_addresses:
        formatted = _format_address(raw_addr)
        if not formatted:
            continue
        if not formatted["address1"] and not formatted["city"]:
            continue
        if formatted["is_billing"]:
            billing_address = formatted
        else:
            shipping_addresses.append(formatted)

    raw_contacts = data.get("Contacts") or []
    contacts = [_format_contact(contact) for contact in raw_contacts if contact]
    contacts = [c for c in contacts if c and (c["name"] or c["email"] or c["phone"])]

    tier_level = data.get("CustomerTierLevel")
    tier_name = tier_name_resolver(tier_level) if tier_name_resolver else None
    if not tier_name:
        tier_name = "Unknown"

    status_val = data.get("Status")
    status_map = {1: "Active", 0: "Inactive"}
    status_text = status_map.get(status_val, str(status_val) if status_val is not None else "Unknown")

    return {
        "customer_id": data.get("CustomerId"),
        "code": data.get("Code") or "",
        "company_name": data.get("CompanyName") or "",
        "dba": data.get("Dba") or "",
        "license": data.get("License") or "",
        "status": status_text,
        "status_code": status_val,
        "sales_type": data.get("SalesType"),
        "tier_level_id": tier_level,
        "tier_level_name": tier_name,
        "created_on": data.get("CreatedOn") or "",
        "billing_address": billing_address,
        "shipping_addresses": shipping_addresses,
        "contacts": contacts,
        "gsa_url": f"http://gsa.dnacouturela.com/Customer/Detail/{customer_id}",
    }


def assemble_customer_detail(
    customer_id: str | int,
    *,
    customer_fetcher: Callable[[int], dict[str, Any]] = gsa.get_customer,
    tier_map_fetcher: Callable[[], dict[Any, str]] | None = None,
) -> dict[str, Any]:
    try:
        cid = int(customer_id)
    except (ValueError, TypeError) as exc:
        raise InvalidCustomerIdError("Invalid customer ID") from exc

    result = customer_fetcher(cid)
    if not result.get("success"):
        raise CustomerNotFoundError("Customer not found in GSA")
    data = result.get("data") or {}
    tier_map = tier_map_fetcher() if tier_map_fetcher else {}
    return build_customer_detail_contract(data, customer_id=cid, tier_name_resolver=lambda tier_id: tier_map.get(tier_id))
