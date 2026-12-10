# SCORM 2004 4th edition XML schemas

Upstream is the official Advanced Distributed Learning [4th Edition Sample RTE, xml/xsd](https://github.com/adlnet/SCORM-2004-4ed-SampleRTE/tree/d22df2c4bc80836aefd99762edd99627bacd1cb7/xml/xsd). The source revision is `d22df2c4bc80836aefd99762edd99627bacd1cb7`. Retrieved on 2026-11-27. Each original blob was checked against the pinned Git tree before packaging.

The [upstream README](https://github.com/adlnet/SCORM-2004-4ed-SampleRTE/blob/d22df2c4bc80836aefd99762edd99627bacd1cb7/README.md#license) identifies Copyright © 2016 Advanced Distributed Learning and the Apache License 2.0. See the included LICENSE-Apache-2.0.txt. Upstream IMS Global Learning Consortium and W3C notices remain in their respective files. The [IMS content packaging specification](https://www.imsglobal.org/content/packaging/) and [W3C XML specification resources](https://www.w3.org/XML/1998/namespace) identify the respective component owners.

The one upstream modification, marked in the header of `imscp_v1p1.xsd`, directs the W3C XML namespace import to the supplied `xml.xsd` for offline operation. `scorm2004.xsd` is an OrOn validation driver that imports the five schema namespaces together so cross-namespace extensions are checked. Validate `imsmanifest.xml` with this driver. The five primary XSDs retain their own target namespaces. The metadata-free package uses the CAM envelope with schema and schemaversion. This bundle excludes the optional IEEE LOM extensions. The XML Schema DTDs are supplied for parsers that resolve the declaration in `xml.xsd`.

Manifest `xsi:schemaLocation` pairs, relative to the package root:

| Namespace | Path |
| --- | --- |
| http://www.imsglobal.org/xsd/imscp_v1p1 | schemas/imscp_v1p1.xsd |
| http://www.adlnet.org/xsd/adlcp_v1p3 | schemas/adlcp_v1p3.xsd |
| http://www.adlnet.org/xsd/adlseq_v1p3 | schemas/adlseq_v1p3.xsd |
| http://www.adlnet.org/xsd/adlnav_v1p3 | schemas/adlnav_v1p3.xsd |
| http://www.imsglobal.org/xsd/imsss | schemas/imsss_v1p0.xsd |

Offline reproduction with Python and lxml:

```python
from lxml import etree
parser = etree.XMLParser(resolve_entities=False, no_network=True)
validator = etree.XMLSchema(etree.parse("schemas/scorm2004.xsd", parser))
validator.assertValid(etree.parse("imsmanifest.xml", parser))
```

The XML validator covers schema structure. Runtime calls, package resource existence, sequencing behaviour and LMS interoperability require their own checks.
