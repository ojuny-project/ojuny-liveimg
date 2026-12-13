from ojuny_liveimg.devices import partition_path


def test_partition_path_disk():
    assert partition_path("/dev/sda", 1) == "/dev/sda1"


def test_partition_path_digit_disk():
    assert partition_path("/dev/nvme0n1", 2) == "/dev/nvme0n1p2"
