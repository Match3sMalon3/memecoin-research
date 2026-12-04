import struct, sys
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'recorder'))
from pump_recorder_v2 import b58, TRADE_EVENT
def full(b):
    """complete TradeEvent decode per official IDL; returns dict or None"""
    if b[:8]!=TRADE_EVENT or len(b)<262: return None
    u=lambda o: struct.unpack_from("<Q",b,o)[0]
    d=dict(mint=b58(b[8:40]),sol=u(40),tok=u(48),is_buy=b[56],user=b58(b[57:89]),ts=struct.unpack_from("<q",b,89)[0],
           vsol=u(97),vtok=u(105),rsol=u(113),fee=u(169),cfee=u(217))
    n=struct.unpack_from("<I",b,258)[0]; o=262; d['ix']=b[o:o+n].decode(errors='replace'); o+=n
    try:
        d['mayhem']=b[o]; o+=1; d['cashback']=u(o+8); o+=16; d['buyback']=u(o+8); o+=16
        k=struct.unpack_from("<I",b,o)[0]; o+=4+34*k
        d['quote']=b58(b[o:o+32]) if any(b[o:o+32]) else 'SOL'; o+=32
        d['qamt']=u(o); d['vq']=u(o+8); d['rq']=u(o+16)
    except struct.error: d['tail']='short'
    return d
