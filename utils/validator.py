from .network import check_rpki_validation

class RPKIValidator:
    def __init__(self, parent=None):
        self.parent = parent

    def validate(self, prefix, asn):
        """
        اعتبارسنجی RPKI برای یک prefix و ASN.
        """
        asn_str = f"AS{asn}" if asn != 0 and asn != -1 else ""
        result = check_rpki_validation(prefix, asn_str)
        validity = result.get('status', 'error')
        roas = result.get('validating_roas', [])
        roas_str = "; ".join([f"origin:{r['origin']}, prefix:{r['prefix']}" for r in roas if r['validity'] == "valid"]) if roas else ""
        return validity, roas_str