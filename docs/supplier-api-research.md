# Supplier API research

Research date: 2026-12-03.

This document records public information about supplier APIs for a bill of materials.
Access, limits, prices, and terms can change. Speak to each supplier about them before use.
The research did not include tests with API credentials.

## Electronics suppliers

### DigiKey

The Product Information API searches for parts and gives product data, prices, and stock.
Register a developer account and application. Production access uses an organization and OAuth 2.0.
The published quota is 1,000 requests per day and 120 requests per minute.
The API agreement limits the use and display of data. For some downstream websites, written approval is necessary.

Sources: [Product Information](https://developer.digikey.com/product-details/product-information), [developer resources](https://developer.digikey.com/resources), [API agreement](https://developer.digikey.com/api-user-agreement).

### Mouser

The Search API searches by keyword or part number. It gives stock, prices, lead time, order multiples, and other data.
Register a My Mouser account and request an API key.
The published limits are 30 calls per minute, 1,000 calls per day, and 50 results per call.
The response includes up to four price breaks.

Source: [Mouser Search API](https://eu.mouser.com/en/api-search/).

### Adafruit

The public JSON API gives product and category lists and individual product records.
The documentation does not state that an API key is necessary.
Adafruit specifies a maximum of five requests per minute and prohibits direct links to its images.
Its page states permission for online-store use. Ask Adafruit about other uses.

Source: [Adafruit Products API](https://www.adafruit.com/products_api).

### SparkFun

This research did not find official product API documentation.
Part-DB states that it reads a shop GraphQL endpoint and product pages.
That interface is not an official API and can change. Ask SparkFun about access and terms.

Source: [Part-DB information providers](https://docs.part-db.de/usage/information_provider_system.html).

### LCSC

LCSC lists APIs for product search, product details, prices, stock, carts, and orders.
Its API instructions specify a key and signed requests. Speak to LCSC about the credentials for the current version.
The research did not find a public request limit or price.

Sources: [LCSC API list](https://www.lcsc.com/agent/list?urlKey=list), [API instructions](https://www.lcsc.com/docs/openapi/index.html).

### Newark, Farnell, and element14

These regional brands share an API family. The Product Search API gives product data, prices, and stock.
Register on the partner portal and request a key. Contract prices use additional customer credentials.
The portal mentions a courtesy allowance, but does not state its quantity.

Sources: [partner portal](https://partner.element14.com/), [Product Search API](https://partner.element14.com/docs/Product_Search_API_REST__Description).

### TME

The Product API gives product data, prices, stock, and documents.
Register a customer account and a developer account. Link an application and use OAuth 2.0.
Some product endpoints accept up to 50 part numbers per request.
Applications made after May 14, 2026 use API v2. The research did not find a general request limit.

Sources: [access instructions](https://developers.tme.eu/en/how-to-start), [API v2](https://developers.tme.eu/en/api-doc/v2).

### Arrow and Verical

The Pricing & Availability API searches for parts and gives prices and stock.
Request a login and API key. The API supports searches for multiple parts.
Arrow lists 50 requests per second for Arrow.com and Verical, and three per second for premium APIs.
The premium MyArrow API uses separate credentials and can give customer-specific prices.

Sources: [Arrow API](https://developers.arrow.com/api/), [API solutions](https://www.arrow.com/en/resources/api-solutions.html), [MyArrow](https://my.arrow.com/more).

### Future Electronics

The Product API gives product data, prices, and stock. It has single-part and batch endpoints.
Request a key. A sales representative gives the next steps, and access is subject to approval.
Future states that the API has no cost for customers. The research did not find a request limit.

Sources: [API solutions](https://www.futureelectronics.com/api-solutions?loc=2), [API documentation](https://documenter.getpostman.com/view/18706946/UzBvFhcj).

### Avnet

A published Product API guide describes product searches and a subscription key.
The guide also describes credentials for customer-specific prices.
Ask Avnet about current access, cost, limits, and terms.

Source: [Avnet Product API guide](https://www.avnet.com/wcm/connect/ad6eab30-18b1-4ee2-a4a6-ab6d93a2b74f/Avnet-Digital-Experience-Product-API-V8.pdf?CVID=pigQKT6&MOD=AJPERES).

### RS

A nonproduction portal describes a Product Lookup API for part data, price breaks, specifications, and stock.
It lists an account and subscription process. The listed plans are on a nonproduction portal.
Ask RS about production access, cost, and limits.

Source: [RS Product Lookup](https://api-portal.nonprod.rs-online.com/product/12232).

## Industrial suppliers

### McMaster-Carr

The Product Information API gives approved customers specifications, prices, images, CAD files, and datasheets.
Contact [eCommerce@mcmaster.com](mailto:eCommerce@mcmaster.com) to request access.
McMaster supplies a client certificate. Login gives a bearer token.

The API uses a list of subscribed products. It limits the total and the number added each day.
The published request list does not show a general catalog search endpoint.
The changes endpoint does not report price changes. A separate price endpoint gives the current price.
CAD requests have a rate limit. The documentation does not state its value.

The API terms limit data use to internal company systems. Written consent is necessary before use or sharing with third parties.
The terms also restrict competitor comparisons disclosed to third parties. Ask McMaster about the intended use.
McMaster also offers a punchout catalog and electronic procurement documents.

Sources: [Product Information API](https://www.mcmaster.com/help/api), [terms](https://www.mcmaster.com/termsandconditions), [procurement options](https://www.mcmaster.com/eprocurement/).

### Grainger

The research did not find official public documentation for a self-service product API.
Grainger offers a punchout catalog and electronic procurement documents. The catalog gives product data, prices, and stock.
Its published procurement material lists OCI and cXML support.
Contact Grainger ePro Customer Care at 877-202-2592 to ask about product lookup access and terms.
Unofficial third-party services exist. Their access and data rights are not established by this research.

Sources: [Grainger digital solutions](https://secure.in.gov/idoa/procurement/files/QPA80947_eComm_DigitalSolutionsOverview.pdf), [eProcurement support](https://www.grainger.com/content/eProcurementCertification).

## Multi-supplier data services

### Nexar and Octopart

Nexar supplies a GraphQL API for component data, prices, and stock. It is a data service, not a supplier.
Ask Nexar about current costs, limits, and rights to use the data.

Source: [Nexar FAQ](https://support.nexar.com/support/solutions/articles/101000497890-frequently-asked-questions).

### TrustedParts

The Inventory API gives data from authorized distributors, including stock, prices, lead times, and datasheet links.
TrustedParts states that the API is free. Examine its registration process and terms.

Source: [TrustedParts API resources](https://www.trustedparts.com/en/docs/api).

### OEMsecrets

The Part Search API gives product data, prices, stock, and specifications from multiple distributors.
A trial key has a limit of 10 requests per day. Contact OEMsecrets for additional access.

Source: [OEMsecrets API](https://www.oemsecrets.com/api).

## Notes for a bill-of-materials tool

Mouser, DigiKey, LCSC, Arrow, TME, and the Newark API family are candidates for direct adapters.
TrustedParts and Nexar are candidates for access to data from multiple distributors.
Keep the supplier part number, manufacturer part number, currency, quantity, price breaks, stock, and retrieval time.
A search result is a candidate until the manufacturer and part number match.
Speak to each supplier about data rights, country, account prices, quotas, and costs before use.
