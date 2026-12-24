"""Compatibilidade do helper de literais PowerShell usado pela rede. Não contém operações de disco."""

def literal(value):
    """Escapa um valor retornado pelo Windows como literal PowerShell."""
    if not isinstance(value,str) or not value or len(value)>1024 or any(c in value for c in "\r\n\0"):
        raise ValueError("Identidade inválida.")
    return "'" + value.replace("'","''") + "'"
