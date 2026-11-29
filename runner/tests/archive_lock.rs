
use rizpaq_task::lock;

#[test]
fn base_part_and_mask_share_lock_path() {
    let base = r"C:\Arc\arc.zpaq";
    let part = r"C:\Arc\arc_00000001.zpaq";
    let mask = r"C:\Arc\arc_????????.zpaq";
    assert_eq!(lock::archive_lock_path(base), lock::archive_lock_path(part));
    assert_eq!(lock::archive_lock_path(base), lock::archive_lock_path(mask));
}
