"""Reproduce the paired A1 mini fit check independently."""
from contours import turn_shop
from studio.fit_coupon import gauge

if __name__=='__main__':
    folder,report=gauge(turn_shop.spec())
    print(folder,report['total_grams'],report['total_seconds'])
